from __future__ import annotations

from assistant_core.document_library_store import DocumentLibraryStore
from assistant_core.plugins.contracts import AssistantPlugin, PluginContext
from assistant_core.types import PluginDescriptor, PluginResult, PluginTask
from assistant_core.utils import normalize_text


DOCUMENT_HINTS = ("pdf", "documento", "documentos", "biblioteca", "arquivo salvo", "arquivos salvos")
DOCUMENT_OVERVIEW_HINTS = (
    "resumo",
    "resuma",
    "assunto principal",
    "assunto princial",
    "tema principal",
    "tema princial",
    "visao geral",
    "visão geral",
    "do que se trata",
    "todo o assunto",
    "todo o conteudo",
    "conteudo do documento",
)


class DocumentLibraryPlugin(AssistantPlugin):
    descriptor = PluginDescriptor(
        id="document_library",
        display_name="Biblioteca de Documentos",
        capabilities=["document_search", "pdf_library"],
        enabled_by_default=True,
        safety_level="medium",
        kind="local",
    )

    def __init__(self, store: DocumentLibraryStore) -> None:
        self.store = store

    def can_handle(self, text: str) -> bool:
        normalized = normalize_text(text)
        if any(hint in normalized for hint in DOCUMENT_HINTS):
            return True
        return self.store.match_document_in_text(normalized) is not None

    def plan(self, text: str, context: PluginContext) -> list[PluginTask]:
        normalized = normalize_text(text)
        is_multi_doc = any(phrase in normalized for phrase in ("nos documentos", "nos arquivos", "na biblioteca", "nos pdfs", "em todos os documentos", "nos relatorios"))
        matched = self.store.match_document_in_text(text) if not is_multi_doc else None
        params = {"document_id": matched.id} if matched is not None else {}
        return [PluginTask(id="document-library-1", plugin_id=self.descriptor.id, query=text.strip(), params=params, cache_ttl_s=300)]

    async def execute(self, task: PluginTask, context: PluginContext) -> PluginResult:
        document_id = str(task.params.get("document_id", "") or "")
        if not document_id:
            normalized_q = normalize_text(task.query)
            is_multi_doc = any(phrase in normalized_q for phrase in ("nos documentos", "nos arquivos", "na biblioteca", "nos pdfs", "em todos os documentos", "nos relatorios"))
            if not is_multi_doc:
                matched = self.store.match_document_in_text(task.query)
                if matched is not None:
                    document_id = matched.id
        overview_mode = self._needs_document_overview(task.query)
        match_limit = 10 if overview_mode else 5
        matches = self.store.search_chunks(task.query, document_id=document_id or None, limit=match_limit)
        if document_id and overview_mode:
            matches = self._merge_matches(matches, self.store.get_document_overview(document_id, limit=match_limit), limit=match_limit)
        if not matches:
            target_name = ""
            if document_id:
                document = self.store.get_document(document_id)
                target_name = document.title if document is not None else ""
            direct_response = (
                f"Nao encontrei trechos relevantes no documento '{target_name}' para responder com seguranca."
                if target_name
                else "Nao encontrei trechos relevantes na biblioteca de documentos para responder com seguranca."
            )
            return PluginResult(
                plugin_id=self.descriptor.id,
                ok=True,
                summary="Nenhum trecho relevante encontrado na biblioteca de documentos.",
                data={"matches": [], "document_id": document_id, "overview_mode": overview_mode},
                sources=[],
                direct_response=direct_response,
                persistable=False,
            )

        sources = [match.to_source() for match in matches]
        summary_target = matches[0].document_title if document_id else "biblioteca local"
        summary_label = "trechos selecionados para resumo" if overview_mode else "trechos encontrados"
        return PluginResult(
            plugin_id=self.descriptor.id,
            ok=True,
            summary=f"{len(matches)} {summary_label} em {summary_target}.",
            data={
                "matches": [
                    {
                        "document_id": match.document_id,
                        "document_title": match.document_title,
                        "page_number": match.page_number,
                        "chunk_index": match.chunk_index,
                        "text": match.text,
                        "score": match.score,
                        "bm25_score": match.bm25_score,
                        "semantic_score": match.semantic_score,
                        "fusion_score": match.fusion_score,
                        "rerank_score": match.rerank_score,
                        "search_mode": match.search_mode,
                    }
                    for match in matches
                ],
                "document_id": document_id,
                "overview_mode": overview_mode,
            },
            sources=sources,
            persistable=False,
        )

    def _needs_document_overview(self, text: str) -> bool:
        normalized = normalize_text(text)
        return any(hint in normalized for hint in DOCUMENT_OVERVIEW_HINTS)

    def _merge_matches(self, primary: list, fallback: list, *, limit: int) -> list:
        merged = list(primary)
        seen = {(item.document_id, item.page_number, item.chunk_index) for item in primary}
        for item in fallback:
            key = (item.document_id, item.page_number, item.chunk_index)
            if key in seen:
                continue
            merged.append(item)
            seen.add(key)
            if len(merged) >= limit:
                break
        return merged[:limit]
