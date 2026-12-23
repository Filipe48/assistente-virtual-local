from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Sequence

from assistant_core.embeddings import LocalEmbeddingModel, cosine_similarity
from assistant_core.types import EvidenceBundle, OrchestratorDecision
from assistant_core.utils import keyword_terms, normalize_text


NUMERIC_UNIT_PATTERN = re.compile(
    r"(?P<value>\d+(?:[.,]\d+)?)\s*(?P<unit>dias?|meses|m\u00eas|anos?|horas?|minutos?|%|porcento|por cento|reais|r\$|usuarios?|contas?|vezes|x)",
    re.IGNORECASE,
)
RAW_NUMBER_PATTERN = re.compile(r"\b\d+(?:[.,]\d+)?\b")
CITATION_TAG_PATTERN = re.compile(r"\[EVIDENCE_(?P<num>\d+)\]", re.IGNORECASE)

GENERIC_NOISE_TERMS = {
    "qual", "quais", "como", "onde", "quando", "quem", "porque", "por que", "para",
    "documento", "documentos", "pdf", "arquivo", "favor", "sobre", "esse", "este",
    "nessa", "nesta", "consulte", "verifique", "diga", "explique", "informe",
    "apresentado", "apresentados", "mencionado", "mencionados", "citado", "citados",
    "acordo", "segundo", "conforme", "relação", "relacao", "consta", "diz",
    "existe", "existem", "informação", "informacao", "informacoes", "detalhe", "detalhes",
    "sim", "nao", "sao", "uma", "uns", "umas", "pelo", "pela", "pelos", "pelas"
}


@dataclass(slots=True)
class ValidationClaim:
    text: str
    is_supported: bool
    confidence: float
    matched_evidence_id: str | None = None
    reason: str = ""
    is_contradictory: bool = False


@dataclass(slots=True)
class ValidationResult:
    status: str  # "GROUNDED", "PARTIALLY_GROUNDED", "UNGROUNDED", "CONTRADICTORY", "INSUFFICIENT_EVIDENCE", "INVALID", "NOT_RELEVANT"
    grounding_score: float
    supported_claims: list[ValidationClaim] = field(default_factory=list)
    unsupported_claims: list[ValidationClaim] = field(default_factory=list)
    is_valid: bool = True
    relevance_score: float = 1.0
    completeness_score: float = 1.0
    correction_prompt: str = ""
    latency_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "grounding_score": round(self.grounding_score, 4),
            "supported_claims_count": len(self.supported_claims),
            "unsupported_claims_count": len(self.unsupported_claims),
            "is_valid": self.is_valid,
            "relevance_score": round(self.relevance_score, 4),
            "completeness_score": round(self.completeness_score, 4),
            "latency_ms": round(self.latency_ms, 2),
        }


class ResponseValidator:
    """Validates grounding, consistency, relevance and completeness of LLM answers against RAG evidence."""

    def __init__(
        self,
        embedding_model: LocalEmbeddingModel | None = None,
        *,
        semantic_threshold: float = 0.45,
        strict_numeric: bool = True,
    ) -> None:
        self.embedding_model = embedding_model
        self.semantic_threshold = semantic_threshold
        self.strict_numeric = strict_numeric

    def validate(
        self,
        query: str,
        answer: str,
        evidence: EvidenceBundle,
        decision: OrchestratorDecision,
    ) -> ValidationResult:
        start_time = time.perf_counter()

        # 1. Deterministic Layer: Empty or Technical Errors
        cleaned_answer = (answer or "").strip()
        if not cleaned_answer:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return ValidationResult(
                status="INVALID",
                grounding_score=0.0,
                is_valid=False,
                correction_prompt="A resposta gerada veio vazia. Por favor, forneca uma resposta objetiva e completa.",
                latency_ms=elapsed_ms,
            )

        if any(err_sig in cleaned_answer for err_sig in ("Traceback (most recent call last)", "llama_tokenize", "CUDA error")):
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return ValidationResult(
                status="INVALID",
                grounding_score=0.0,
                is_valid=False,
                correction_prompt="Ocorreu um erro tecnico interno durante a geracao. Reformule a resposta.",
                latency_ms=elapsed_ms,
            )

        # 2. Check if query depends on document or web evidence
        uses_evidence = (
            "document_library" in decision.needed_plugins
            or "web_search" in decision.needed_plugins
            or any(r.plugin_id in ("document_library", "web_search") for r in evidence.results)
        )
        has_evidence = any(r.plugin_id == "document_library" and r.data.get("matches") for r in evidence.results) or bool(evidence.sources)

        # If question is general/conversational without external evidence requirements
        if not uses_evidence:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return ValidationResult(
                status="GROUNDED",
                grounding_score=1.0,
                is_valid=True,
                relevance_score=1.0,
                completeness_score=1.0,
                latency_ms=elapsed_ms,
            )

        # If question demanded external evidence but none was found
        if uses_evidence and not has_evidence:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            admits_absence = self._check_admits_absence(cleaned_answer)
            if admits_absence:
                return ValidationResult(
                    status="INSUFFICIENT_EVIDENCE",
                    grounding_score=1.0,
                    is_valid=True,
                    relevance_score=1.0,
                    completeness_score=1.0,
                    latency_ms=elapsed_ms,
                )
            else:
                return ValidationResult(
                    status="INSUFFICIENT_EVIDENCE",
                    grounding_score=0.0,
                    is_valid=False,
                    correction_prompt="Nao ha evidencias suficientes para responder a este pedido. Informe com clareza que nao foram encontradas informacoes suficientes.",
                    latency_ms=elapsed_ms,
                )

        # 3. Extract Evidence Chunks & Texts
        evidence_chunks: list[tuple[str, str]] = []  # (id, text)
        idx = 1
        for result in evidence.results:
            if result.plugin_id == "document_library" and result.data.get("matches"):
                for m in result.data.get("matches", []):
                    title = m.get("document_title", "Doc")
                    page = m.get("page_number", 1)
                    text = str(m.get("text", "")).strip()
                    if text:
                        evidence_chunks.append((f"EVIDENCE_{idx}", f"{title} (p. {page}): {text}"))
                        idx += 1
            elif result.sources:
                for s in result.sources:
                    snip = str(s.get("snippet", "")).strip()
                    label = str(s.get("label", "") or s.get("title", "")).strip()
                    if snip:
                        chunk_text = f"{label}: {snip}" if label else snip
                        evidence_chunks.append((f"EVIDENCE_{idx}", chunk_text))
                        idx += 1

        all_evidence_text = " ".join(t[1] for t in evidence_chunks)
        evidence_numbers = self._extract_numbers_with_context(all_evidence_text)
        all_evidence_raw_numbers = set(RAW_NUMBER_PATTERN.findall(all_evidence_text))
        query_raw_numbers = set(RAW_NUMBER_PATTERN.findall(query))
        valid_evidence_ids = {t[0] for t in evidence_chunks}

        # 4. Relevance Check (Lexical + Semantic)
        relevance_score = self._compute_relevance(query, cleaned_answer, all_evidence_text)
        if relevance_score < 0.20:
            elapsed_ms = (time.perf_counter() - start_time) * 1000.0
            return ValidationResult(
                status="NOT_RELEVANT",
                grounding_score=0.0,
                is_valid=False,
                relevance_score=relevance_score,
                correction_prompt="A resposta anterior nao respondeu diretamente a pergunta do usuario. Responda com foco exclusivo no que foi perguntado.",
                latency_ms=elapsed_ms,
            )

        # 5. Claim Extraction & Multi-Factor Verification
        sentences = self._split_into_claims(cleaned_answer)
        supported_claims: list[ValidationClaim] = []
        unsupported_claims: list[ValidationClaim] = []
        has_contradiction = False
        admits_partial_absence = False
        has_fake_citation = False

        for sentence in sentences:
            if self._is_meta_or_conversational(sentence):
                supported_claims.append(ValidationClaim(text=sentence, is_supported=True, confidence=1.0, reason="meta_conversational"))
                continue

            if self._check_admits_absence(sentence):
                admits_partial_absence = True
                supported_claims.append(ValidationClaim(text=sentence, is_supported=True, confidence=1.0, reason="safely_admits_absence"))
                continue

            # Check fake citations in claim
            found_citations = CITATION_TAG_PATTERN.findall(sentence)
            for c_num in found_citations:
                c_tag = f"EVIDENCE_{c_num}"
                if c_tag not in valid_evidence_ids:
                    has_fake_citation = True

            claim_numbers = self._extract_numbers_with_context(sentence)
            claim_contradiction = False
            unsupported_number = False

            norm_sent = normalize_text(sentence)
            sent_terms = set(keyword_terms(norm_sent, limit=12)) - GENERIC_NOISE_TERMS

            # Find candidate chunks that do not contradict the subject entity
            valid_candidate_chunks = []
            for ev_id, ev_text in evidence_chunks:
                norm_ev = normalize_text(ev_text)
                if "bronze" in norm_sent and "ouro" in norm_ev and "bronze" not in norm_ev:
                    continue
                if "ouro" in norm_sent and "bronze" in norm_ev and "ouro" not in norm_ev:
                    continue
                valid_candidate_chunks.append((ev_id, ev_text))

            if not valid_candidate_chunks:
                valid_candidate_chunks = evidence_chunks

            best_chunk_id, best_chunk_text, best_chunk_overlap = None, "", 0.0
            for ev_id, ev_text in valid_candidate_chunks:
                norm_ev = normalize_text(ev_text)
                ev_terms = set(keyword_terms(norm_ev, limit=30)) - GENERIC_NOISE_TERMS
                if sent_terms:
                    overlap = len(sent_terms.intersection(ev_terms)) / len(sent_terms)
                    if overlap > best_chunk_overlap:
                        best_chunk_overlap = overlap
                        best_chunk_id = ev_id
                        best_chunk_text = ev_text

            # If the claim has numeric quantities, verify against the best matching chunk
            if claim_numbers:
                if best_chunk_text:
                    best_ev_numbers = self._extract_numbers_with_context(best_chunk_text)
                    for num_unit, num_vals in claim_numbers.items():
                        if num_unit in best_ev_numbers:
                            ev_vals = best_ev_numbers[num_unit]
                            for num_val in num_vals:
                                if num_val not in ev_vals:
                                    claim_contradiction = True
                                    has_contradiction = True
                                    break
                        elif num_unit not in evidence_numbers:
                            unsupported_number = True
                else:
                    unsupported_number = True

            # Also check raw numbers asserting specific quantities (excluding citation IDs like [EVIDENCE_1])
            cleaned_sentence_numbers = CITATION_TAG_PATTERN.sub("", sentence)
            sentence_raw_numbers = set(RAW_NUMBER_PATTERN.findall(cleaned_sentence_numbers))
            unsupported_raw_numbers = sentence_raw_numbers - all_evidence_raw_numbers - query_raw_numbers
            if unsupported_raw_numbers:
                unsupported_number = True

            if claim_contradiction:
                unsupported_claims.append(
                    ValidationClaim(
                        text=sentence,
                        is_supported=False,
                        confidence=0.0,
                        reason="numeric_contradiction",
                        is_contradictory=True,
                    )
                )
                continue

            if unsupported_number:
                unsupported_claims.append(
                    ValidationClaim(
                        text=sentence,
                        is_supported=False,
                        confidence=0.0,
                        reason="unsupported_numeric_invention",
                        is_contradictory=False,
                    )
                )
                continue

            is_supported, conf, matched_id, reason, is_contra = self._verify_claim_support(sentence, evidence_chunks)
            if is_contra:
                has_contradiction = True
                unsupported_claims.append(
                    ValidationClaim(
                        text=sentence,
                        is_supported=False,
                        confidence=conf,
                        reason=reason,
                        is_contradictory=True,
                    )
                )
            elif is_supported:
                supported_claims.append(
                    ValidationClaim(
                        text=sentence,
                        is_supported=True,
                        confidence=conf,
                        matched_evidence_id=matched_id,
                        reason=reason,
                    )
                )
            else:
                unsupported_claims.append(
                    ValidationClaim(
                        text=sentence,
                        is_supported=False,
                        confidence=conf,
                        reason=reason,
                    )
                )

        total_content_claims = len(supported_claims) + len(unsupported_claims)
        grounding_score = (len(supported_claims) / total_content_claims) if total_content_claims > 0 else 1.0

        # Completeness Check
        completeness_score = self._compute_completeness(query, cleaned_answer, all_evidence_text)

        # Final Status Decision
        if has_contradiction:
            status = "CONTRADICTORY"
            is_valid = False
            correction_prompt = (
                "A resposta anterior continha informacoes contraditorias ou numeros incorretos em relacao aos documentos. "
                "Responda utilizando ESTRITAMENTE os valores, prazos e regras exatas contidas nas evidencias fornecidas. "
                "Nao invente nenhum numero ou condicao."
            )
        elif has_fake_citation:
            status = "UNGROUNDED"
            is_valid = False
            correction_prompt = (
                "A resposta citou fontes ou identificadores de evidencia inexistentes. "
                "Utilize apenas os fatos presentes nos documentos fornecidos sem inventar marcadores de citacao."
            )
        elif len(unsupported_claims) > 0 and len(supported_claims) == 0:
            status = "UNGROUNDED"
            is_valid = False
            correction_prompt = (
                "A resposta anterior continha afirmacoes nao fundamentadas pelos documentos fornecidos. "
                "Responda novamente utilizando APENAS os fatos comprovados nas evidencias. "
                "Se alguma parte do pedido nao estiver nos documentos, declare explicitamente que o documento nao menciona."
            )
        elif admits_partial_absence:
            status = "PARTIALLY_GROUNDED"
            is_valid = True
            correction_prompt = ""
        elif grounding_score >= 0.70 and len(unsupported_claims) == 0:
            status = "GROUNDED"
            is_valid = True
            correction_prompt = ""
        elif grounding_score >= 0.50:
            status = "PARTIALLY_GROUNDED"
            is_valid = True
            correction_prompt = ""
        else:
            status = "UNGROUNDED"
            is_valid = False
            correction_prompt = (
                "A resposta anterior continha afirmacoes nao fundamentadas pelos documentos fornecidos. "
                "Responda novamente utilizando APENAS os fatos comprovados nas evidencias. "
                "Se alguma parte do pedido nao estiver nos documentos, declare explicitamente que o documento nao menciona."
            )

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        return ValidationResult(
            status=status,
            grounding_score=grounding_score,
            supported_claims=supported_claims,
            unsupported_claims=unsupported_claims,
            is_valid=is_valid,
            relevance_score=relevance_score,
            completeness_score=completeness_score,
            correction_prompt=correction_prompt,
            latency_ms=elapsed_ms,
        )

    def _split_into_claims(self, text: str) -> list[str]:
        cleaned = text.strip()
        raw_sentences = re.split(r"(?<=[.!?;\n])\s+", cleaned)
        claims: list[str] = []
        for s in raw_sentences:
            s = s.strip()
            if not s:
                continue
            sub_clauses = re.split(r",\s*enquanto\s+|\s+e\s+o\s+|\s+e\s+a\s+|;\s*", s)
            for part in sub_clauses:
                part = part.strip()
                if len(part) >= 10:
                    claims.append(part)
        return claims or [cleaned]

    def _is_meta_or_conversational(self, sentence: str) -> bool:
        norm = f" {normalize_text(sentence)} "
        meta_phrases = (
            " ola ", " tudo bem ", " como posso ajudar ", " vamos ver ",
            " se quiser posso ajudar ", " posso te ajudar ", " espero ter ajudado ",
            " veja bem ", " o que eu entendo e "
        )
        return any(p in norm for p in meta_phrases) and len(norm.split()) < 10

    def _check_admits_absence(self, text: str) -> bool:
        norm = normalize_text(text)
        absence_markers = (
            "nao menciona", "nao encontrei", "nao consta", "nao ha informacoes",
            "nao ha mencao", "nao fala sobre", "nao aborda", "nao contem",
            "nenhum conteudo relacionado", "nao foi possivel encontrar",
            "nao informa", "nao tem nada a ver", "nao ha nada sobre",
            "nao ha nada que", "nao ha nenhum trecho", "nao oferece informacoes",
            "nao trata de", "nao ha mencoes", "nao ha registro",
            "nao especifica", "nao define", "nao esclarece",
            "nao foram encontradas", "nao foram localizadas", "nao foi possivel localizar",
            "nao ha evidencias", "nao ha dados", "nao foram identificados",
            "nao foram identificadas", "sem informacoes", "nao ha informacao",
            "nao ha fontes", "nao foi encontrada", "nao foram encontrados"
        )
        return any(marker in norm for marker in absence_markers)

    def _extract_numbers_with_context(self, text: str) -> dict[str, set[str]]:
        results: dict[str, set[str]] = {}
        for match in NUMERIC_UNIT_PATTERN.finditer(text):
            val = match.group("value")
            raw_unit = match.group("unit")
            if raw_unit:
                unit = normalize_text(raw_unit)
                if unit.startswith("dia"):
                    unit = "dias"
                elif unit.startswith("hora"):
                    unit = "horas"
                elif unit.startswith("mes") or unit.startswith("mês"):
                    unit = "meses"
                elif unit.startswith("ano"):
                    unit = "anos"
                elif "%" in unit or "porcento" in unit or "por cento" in unit:
                    unit = "%"
                elif "real" in unit or "reais" in unit or "r$" in unit:
                    unit = "reais"
                results.setdefault(unit, set()).add(val)
        return results

    def _compute_relevance(self, query: str, answer: str, evidence_text: str = "") -> float:
        q_terms = [t for t in keyword_terms(normalize_text(query), limit=10) if t not in GENERIC_NOISE_TERMS]
        a_norm = normalize_text(answer)
        lex_score = 0.0
        if q_terms:
            matched = sum(1 for t in q_terms if t in a_norm)
            lex_score = matched / len(q_terms)
        else:
            lex_score = 1.0

        sem_score = 0.0
        if self.embedding_model:
            sem_score = self.embedding_model.similarity(query, answer)

        if q_terms and lex_score == 0.0 and sem_score < 0.50:
            return 0.0

        return max(lex_score, sem_score)

    def _compute_completeness(self, query: str, answer: str, evidence_text: str) -> float:
        norm_q = normalize_text(query)
        if " e " in norm_q or " alem de " in norm_q or ("qual" in norm_q and "quanto" in norm_q):
            q_terms = [t for t in keyword_terms(norm_q, limit=8) if t not in GENERIC_NOISE_TERMS]
            if len(q_terms) >= 4:
                a_norm = normalize_text(answer)
                found = sum(1 for t in q_terms if t in a_norm)
                return found / len(q_terms)
        return 1.0

    def _verify_claim_support(self, claim: str, evidence_chunks: list[tuple[str, str]]) -> tuple[bool, float, str | None, str, bool]:
        claim_without_citations = CITATION_TAG_PATTERN.sub("", claim)
        norm_claim = normalize_text(claim_without_citations)
        claim_terms = [t for t in keyword_terms(norm_claim, limit=12) if t not in GENERIC_NOISE_TERMS and t != "evidence"]

        if not claim_terms:
            return True, 1.0, None, "trivial_claim", False

        best_score = 0.0
        best_id: str | None = None
        best_lex = 0.0
        best_sem = 0.0

        for ev_id, ev_text in evidence_chunks:
            norm_ev = normalize_text(ev_text)
            if "bronze" in norm_claim and "ouro" in norm_ev and "bronze" not in norm_ev:
                continue
            if "ouro" in norm_claim and "bronze" in norm_ev and "ouro" not in norm_ev:
                continue

            ev_terms = set(keyword_terms(norm_ev, limit=50))
            matched_terms = [t for t in claim_terms if t in norm_ev]
            lex_score = len(matched_terms) / len(claim_terms)

            sem_score = 0.0
            if self.embedding_model:
                sem_score = self.embedding_model.similarity(claim, ev_text)

            if lex_score > best_lex:
                best_lex = lex_score
                best_id = ev_id
                best_sem = sem_score
                best_score = lex_score

        # If lexical coverage is >= 0.70, it is strongly supported
        if best_lex >= 0.70:
            return True, best_score, best_id, "grounded_lexical_entailment", False
        elif best_lex >= 0.55 and best_sem >= 0.78:
            return True, best_score, best_id, "grounded_semantic_paraphrase", False
        else:
            return False, best_score, None, f"unsupported_predicate_or_novel_terms (lex={best_lex:.2f}, sem={best_sem:.2f})", False
