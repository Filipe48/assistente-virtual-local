from __future__ import annotations

import asyncio
import html.parser
import re
from urllib.parse import urlparse

import httpx
from ddgs import DDGS

from assistant_core.plugins.contracts import AssistantPlugin, PluginContext
from assistant_core.types import PluginDescriptor, PluginResult, PluginTask
from assistant_core.utils import normalize_text, tokenize

TEMPORAL_SEARCH_HINTS = {
    "hoje",
    "agora",
    "atual",
    "atualizado",
    "atualizada",
    "preco",
    "cotacao",
    "clima",
    "noticia",
    "noticias",
    "amanha",
    "ontem",
    "recente",
    "recentes",
    "manchete",
    "manchetes",
    "inflacao",
    "ipca",
    "selic",
}
SEARCH_VERBS = {"pesquise", "busque", "procure", "pesquisar", "buscar", "procurar", "pesquize"}
PRODUCT_INFO_HINTS = {
    "especifica",
    "especificacao",
    "especificacoes",
    "ficha",
    "tecnica",
    "caracteristicas",
    "detalhes",
    "comparativo",
    "comparacao",
}
PRODUCT_DEVICE_HINTS = {"celular", "smartphone", "telefone", "notebook", "tablet", "placa", "gpu", "carro", "veiculo", "processador"}

INJECTION_PATTERNS = [
    re.compile(r"(?i)\bignore\s+(?:all\s+)?(?:previous|prior)\s+instructions\b"),
    re.compile(r"(?i)\bignore\s+as\s+instru[cç][oõ]es\s+anteriores\b"),
    re.compile(r"(?i)\bvoc[eê]\s+agora\s+[eé]\b"),
    re.compile(r"(?i)\b(?:system\s+prompt|instru[cç][aã]o\s+do\s+sistema)\b"),
    re.compile(r"<\|im_start\|>|<\|im_end\|>|\[SYSTEM\]|\[ASSISTANT\]|\[USER\]"),
]


class _SimpleHTMLTextExtractor(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.pieces: list[str] = []
        self._ignore = False
        self._ignore_tags = {"script", "style", "noscript", "svg", "header", "footer", "nav", "aside"}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in self._ignore_tags:
            self._ignore = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self._ignore_tags:
            self._ignore = False

    def handle_data(self, data: str) -> None:
        if not self._ignore:
            text = data.strip()
            if text:
                self.pieces.append(text)

    def get_text(self) -> str:
        return " ".join(self.pieces)


def _sanitize_web_text(text: str) -> str:
    cleaned = str(text or "").strip()
    for pattern in INJECTION_PATTERNS:
        cleaned = pattern.sub("[TRECHO_REMOVIDO_POR_SEGURANCA]", cleaned)
    cleaned = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _extract_best_passage(full_text: str, query_tokens: set[str], max_chars: int = 480) -> str:
    if not full_text:
        return ""
    paragraphs = [p.strip() for p in re.split(r"(?<=[.!?])\s+", full_text) if len(p.strip()) > 30]
    if not paragraphs:
        return full_text[:max_chars].strip()

    scored_paragraphs: list[tuple[float, str]] = []
    for p in paragraphs:
        p_tokens = set(tokenize(normalize_text(p)))
        overlap = len(p_tokens & query_tokens)
        scored_paragraphs.append((overlap, p))

    scored_paragraphs.sort(key=lambda item: item[0], reverse=True)
    best_p = scored_paragraphs[0][1] if scored_paragraphs else full_text
    return best_p[:max_chars].strip()


def _looks_like_specific_product_lookup(text: str) -> bool:
    normalized = normalize_text(text)
    tokens = set(tokenize(normalized))
    has_model_token = any(any(char.isalpha() for char in token) and any(char.isdigit() for char in token) for token in tokens)
    has_spec_hint = bool(tokens & PRODUCT_INFO_HINTS) or "ficha tecnica" in normalized
    has_device_hint = bool(tokens & PRODUCT_DEVICE_HINTS)
    return has_spec_hint and (has_model_token or has_device_hint)


def _build_search_query(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", str(text or "")).strip().strip("?.! ")
    if not cleaned:
        return ""
    cleaned = re.sub(
        r"^(?:pesquise|pesquisar|pesquize|busque|buscar|procure|procurar|veja|ve ai|da uma pesquisada)(?:\s+na\s+(?:web|internet|net|online))?(?:\s+sobre)?\s+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    return cleaned.strip() or str(text or "").strip()


def _score_and_rank_results(items: list[dict[str, str]], query: str, max_results: int = 4) -> list[dict[str, str]]:
    query_tokens = set(tokenize(normalize_text(query))) - {"qual", "o", "a", "os", "as", "de", "da", "do", "em", "e", "que", "para", "sobre", "um", "uma"}
    scored_items: list[tuple[float, dict[str, str]]] = []
    seen_domains: dict[str, int] = {}

    for item in items:
        title = _sanitize_web_text(item.get("title", ""))
        snippet = _sanitize_web_text(item.get("snippet", ""))
        url = str(item.get("url", "")).strip()

        domain = urlparse(url).netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]

        title_tokens = set(tokenize(normalize_text(title)))
        snippet_tokens = set(tokenize(normalize_text(snippet)))

        title_overlap = len(title_tokens & query_tokens)
        snippet_overlap = len(snippet_tokens & query_tokens)

        score = (title_overlap * 2.5) + (snippet_overlap * 1.0)
        # Slight penalty for repeating the exact same domain more than twice
        domain_count = seen_domains.get(domain, 0)
        if domain_count >= 1:
            score -= (domain_count * 0.8)

        scored_items.append((score, {"title": title, "url": url, "snippet": snippet, "domain": domain}))
        seen_domains[domain] = domain_count + 1

    scored_items.sort(key=lambda pair: pair[0], reverse=True)
    return [pair[1] for pair in scored_items[:max_results]]


class WebSearchPlugin(AssistantPlugin):
    descriptor = PluginDescriptor(
        id="web_search",
        display_name="Busca Web",
        capabilities=["web_search", "news", "current_events"],
        enabled_by_default=True,
        safety_level="medium",
        kind="retrieval",
    )

    def can_handle(self, text: str) -> bool:
        normalized = normalize_text(text)
        if any(term in normalized for term in ("hoje", "agora", "noticia", "preco", "cotacao", "clima", "pesquise", "busque", "procure")):
            return True
        tokens = set(tokenize(normalized))
        if tokens & SEARCH_VERBS or tokens & TEMPORAL_SEARCH_HINTS:
            return True
        return _looks_like_specific_product_lookup(text)

    def plan(self, text: str, context: PluginContext) -> list[PluginTask]:
        query = _build_search_query(text) or text.strip()
        return [PluginTask(id="web-search-1", plugin_id=self.descriptor.id, query=query, cache_ttl_s=300)]

    async def _try_expand_snippet(self, url: str, query_tokens: set[str]) -> str | None:
        if not url.startswith(("http://", "https://")):
            return None
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"}
        try:
            async with httpx.AsyncClient(timeout=2.0, follow_redirects=True, headers=headers) as client:
                resp = await client.get(url)
                if resp.status_code == 200 and "text/html" in resp.headers.get("content-type", ""):
                    parser = _SimpleHTMLTextExtractor()
                    parser.feed(resp.text[:65536])  # limit to first 64KB for safety & speed
                    full_text = _sanitize_web_text(parser.get_text())
                    passage = _extract_best_passage(full_text, query_tokens, max_chars=480)
                    if len(passage) > 80:
                        return passage
        except Exception:
            pass
        return None

    async def execute(self, task: PluginTask, context: PluginContext) -> PluginResult:
        raw_results: list[dict[str, str]] = []
        normalized_query = normalize_text(task.query)
        query_tokens = set(tokenize(normalized_query))

        try:
            with DDGS() as ddgs:
                for item in ddgs.text(task.query, max_results=8):
                    raw_results.append(
                        {
                            "title": str(item.get("title", "")),
                            "url": str(item.get("href", "")),
                            "snippet": str(item.get("body", "")),
                        }
                    )
        except Exception as exc:
            return PluginResult(
                plugin_id=self.descriptor.id,
                ok=False,
                summary="Falha na conexao com o servico de busca web.",
                errors=[f"ddgs_error: {exc}"],
            )

        if not raw_results:
            return PluginResult(plugin_id=self.descriptor.id, ok=False, summary="Nenhum resultado encontrado.", errors=["empty_result"])

        ranked_results = _score_and_rank_results(raw_results, task.query, max_results=4)

        # Expand top result if snippet is brief and query requires detailed info
        wants_detailed = any(k in normalized_query for k in ("especific", "porta", "conex", "requisito", "procedimento", "politica", "regra", "como"))
        if wants_detailed and ranked_results:
            top_item = ranked_results[0]
            if len(top_item["snippet"]) < 200:
                expanded = await self._try_expand_snippet(top_item["url"], query_tokens)
                if expanded:
                    top_item["snippet"] = expanded

        sources = [{"label": item["title"], "url": item["url"], "snippet": item["snippet"]} for item in ranked_results]

        return PluginResult(
            plugin_id=self.descriptor.id,
            ok=True,
            summary=f"{len(ranked_results)} fontes selecionadas e verificadas na web.",
            data={"results": ranked_results},
            sources=sources,
            temporal=any(token in normalized_query.split() for token in TEMPORAL_SEARCH_HINTS),
        )

