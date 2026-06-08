from __future__ import annotations

import re

from ddgs import DDGS

from assistant_core.plugins.contracts import AssistantPlugin, PluginContext
from assistant_core.types import PluginDescriptor, PluginResult, PluginTask
from assistant_core.utils import normalize_text, tokenize

TEMPORAL_SEARCH_HINTS = {
    "hoje",
    "agora",
    "atual",
    "atualizado",
    "preco",
    "cotacao",
    "clima",
    "noticia",
    "noticias",
    "amanha",
    "ontem",
}
SEARCH_VERBS = {"pesquise", "busque", "procure", "pesquisar", "buscar", "procurar"}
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
        r"^(?:pesquise|pesquisar|busque|buscar|procure|procurar)(?:\s+na\s+(?:web|internet|online))?(?:\s+sobre)?\s+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    return cleaned.strip() or str(text or "").strip()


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
        if tokens & SEARCH_VERBS:
            return True
        return _looks_like_specific_product_lookup(text)

    def plan(self, text: str, context: PluginContext) -> list[PluginTask]:
        query = _build_search_query(text) or text.strip()
        return [PluginTask(id="web-search-1", plugin_id=self.descriptor.id, query=query, cache_ttl_s=300)]

    async def execute(self, task: PluginTask, context: PluginContext) -> PluginResult:
        results: list[dict[str, str]] = []
        normalized_query = normalize_text(task.query)
        with DDGS() as ddgs:
            for item in ddgs.text(task.query, max_results=5):
                results.append(
                    {
                        "title": str(item.get("title", "")),
                        "url": str(item.get("href", "")),
                        "snippet": str(item.get("body", "")),
                    }
                )
        if not results:
            return PluginResult(plugin_id=self.descriptor.id, ok=False, summary="Nenhum resultado encontrado.", errors=["empty_result"])
        return PluginResult(
            plugin_id=self.descriptor.id,
            ok=True,
            summary=f"{len(results)} resultados coletados na web.",
            data={"results": results},
            sources=[{"label": item["title"], "url": item["url"], "snippet": item["snippet"]} for item in results],
            temporal=any(token in normalized_query.split() for token in TEMPORAL_SEARCH_HINTS),
        )
