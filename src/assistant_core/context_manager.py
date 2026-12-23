from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from assistant_core.providers.base import LLMProvider
    from assistant_core.settings import AppSettings


@dataclass(slots=True)
class ContextBudget:
    total_ctx: int
    system_tokens: int
    question_tokens: int
    evidence_tokens: int
    history_tokens: int
    safety_margin_tokens: int
    reserved_response_tokens: int
    remaining_tokens: int
    history_turns_included: int
    history_turns_removed: int
    truncated_evidence: bool = False
    overflow_fallback_applied: bool = False
    removal_reason: str = ""
    truncation_notes: list[str] = field(default_factory=list)

    @property
    def context_total_tokens(self) -> int:
        return self.total_ctx

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_ctx": self.total_ctx,
            "context_total_tokens": self.total_ctx,
            "system_tokens": self.system_tokens,
            "question_tokens": self.question_tokens,
            "evidence_tokens": self.evidence_tokens,
            "history_tokens": self.history_tokens,
            "safety_margin_tokens": self.safety_margin_tokens,
            "reserved_response_tokens": self.reserved_response_tokens,
            "remaining_tokens": self.remaining_tokens,
            "history_turns_included": self.history_turns_included,
            "history_turns_removed": self.history_turns_removed,
            "truncated_evidence": self.truncated_evidence,
            "overflow_fallback_applied": self.overflow_fallback_applied,
            "removal_reason": self.removal_reason,
            "truncation_notes": list(self.truncation_notes),
        }

    def summary(self) -> str:
        return (
            f"Context Budget: total={self.total_ctx} | system={self.system_tokens} | "
            f"question={self.question_tokens} | evidence={self.evidence_tokens} | "
            f"history={self.history_tokens} (inc={self.history_turns_included}, "
            f"rem={self.history_turns_removed}) | reserve={self.reserved_response_tokens} | "
            f"safety={self.safety_margin_tokens} | remaining={self.remaining_tokens}"
        )


class ContextManager:
    def __init__(self, settings: AppSettings, provider: LLMProvider) -> None:
        self.settings = settings
        self.provider = provider

    def count_tokens(self, text: str) -> int:
        if not text:
            return 0
        if hasattr(self.provider, "count_tokens"):
            return self.provider.count_tokens(text)
        return max(1, int(len(text) / 3.5) + 1)

    def count_messages_tokens(self, messages: list[dict[str, str]]) -> int:
        if not messages:
            return 0
        if hasattr(self.provider, "count_messages_tokens"):
            return self.provider.count_messages_tokens(messages)
        total = 3
        for msg in messages:
            role = str(msg.get("role", ""))
            content = str(msg.get("content", ""))
            total += 4 + self.count_tokens(role) + self.count_tokens(content)
        return total

    def compact_text(self, text: str, max_tokens: int, reason: str = "") -> str:
        """Explicitly truncates text to fit within max_tokens, appending an explicit notice."""
        if not text or max_tokens <= 0:
            return ""
        current_tokens = self.count_tokens(text)
        if current_tokens <= max_tokens:
            return text

        notice = " [... trecho compactado para limite de contexto ...]"
        notice_tokens = self.count_tokens(notice)
        target_tokens = max(1, max_tokens - notice_tokens)

        # Estimate cut point
        ratio = max(0.01, min(1.0, target_tokens / max(1, current_tokens)))
        cut_chars = max(1, int(len(text) * ratio))
        candidate = text[:cut_chars]
        if " " in candidate:
            candidate = candidate.rsplit(" ", 1)[0]

        # Refine candidate with exact tokenizer
        while candidate and self.count_tokens(candidate + notice) > max_tokens:
            if " " in candidate:
                candidate = candidate.rsplit(" ", 1)[0]
            else:
                candidate = candidate[:-1]

        return (candidate + notice).strip()

    def _group_turns(self, turns: list[dict[str, str]]) -> list[list[dict[str, str]]]:
        """Group turns into conversational pairs [user, assistant] to preserve turn structure."""
        groups: list[list[dict[str, str]]] = []
        current_group: list[dict[str, str]] = []
        for turn in turns:
            role = turn.get("role", "")
            if role == "user" and current_group:
                groups.append(current_group)
                current_group = [turn]
            else:
                current_group.append(turn)
        if current_group:
            groups.append(current_group)
        return groups

    def build_context(
        self,
        *,
        user_text: str,
        system_prompt: str,
        recent_turns: list[dict[str, str]],
        evidence_lines: list[str] | None = None,
        feedback_lines: list[str] | None = None,
        target_generation_tokens: int,
        min_response_tokens: int = 128,
        safety_margin: int = 48,
    ) -> tuple[list[dict[str, str]], ContextBudget, int]:
        """
        Calculates context budget and builds the final messages array using token priorities:
        Priority 1: Current user question
        Priority 2: System prompt / core instructions
        Priority 3: RAG Evidence
        Priority 4: Recent conversation history
        Priority 5: Older conversation history
        """
        evidence_lines = evidence_lines or []
        feedback_lines = feedback_lines or []
        total_ctx = int(self.settings.n_ctx)
        truncation_notes: list[str] = []
        overflow_applied = False
        truncated_evidence = False
        removal_reason = ""

        # Priority 2: System Prompt
        system_tokens = self.count_tokens(system_prompt) + 4  # framing overhead

        # Target response reserve (Priority: Reserved before adding history & evidence)
        target_response = max(16, target_generation_tokens)
        min_response = min(min_response_tokens, target_response)

        # Baseline user payload framing
        feedback_block = ""
        if feedback_lines:
            feedback_block = "\n\nFeedback humano relevante para perguntas parecidas:\n" + "\n".join(feedback_lines)

        if evidence_lines:
            base_prompt_template_tokens = self.count_tokens(f"Pergunta do usuario: \n\nEvidencias de plugins:\n{feedback_block}") + 4
        else:
            base_prompt_template_tokens = self.count_tokens(
                f"Pergunta do usuario: \n\nNao ha evidencias de plugins anexadas porque esta e uma resposta geral. "
                f"Responda diretamente pelo seu conhecimento interno, sem mencionar falta de evidencias externas.{feedback_block}"
            ) + 4

        # Priority 1: User Question
        question_tokens = self.count_tokens(user_text)

        # Check extreme overflow for the user question + system prompt + minimum response
        overhead = system_tokens + safety_margin + min_response + base_prompt_template_tokens
        max_allowed_question_tokens = max(10, total_ctx - overhead)
        effective_user_text = user_text
        if question_tokens > max_allowed_question_tokens:
            overflow_applied = True
            note = f"Pergunta do usuário excedeu limite do contexto ({question_tokens} tokens) e foi compactada."
            truncation_notes.append(note)
            effective_user_text = self.compact_text(user_text, max_allowed_question_tokens, reason="overflow_pergunta")
            question_tokens = self.count_tokens(effective_user_text)

        # Calculate budget available for dynamic components (response reserve, evidence, history)
        fixed_cost = system_tokens + question_tokens + base_prompt_template_tokens + safety_margin
        available_total_dynamic = max(0, total_ctx - fixed_cost)

        # Determine response reserve
        # If available dynamic space is smaller than target_response, scale reserve down to min_response
        reserved_response = min(target_response, max(min_response, available_total_dynamic))
        if reserved_response > available_total_dynamic:
            reserved_response = available_total_dynamic

        # Available space for evidence and history
        available_for_evidence_and_history = max(0, available_total_dynamic - reserved_response)

        # Priority 3: Evidence allocation
        included_evidence_lines: list[str] = []
        evidence_tokens = 0
        if evidence_lines:
            evidence_budget = available_for_evidence_and_history
            for line in evidence_lines:
                line_tokens = self.count_tokens(line) + 1
                if evidence_tokens + line_tokens <= evidence_budget:
                    included_evidence_lines.append(line)
                    evidence_tokens += line_tokens
                else:
                    # Try to compact the most relevant evidence if space remains
                    remaining_line_budget = evidence_budget - evidence_tokens
                    if remaining_line_budget >= 30:
                        compacted_line = self.compact_text(line, remaining_line_budget, reason="ajuste_evidencia")
                        if compacted_line:
                            included_evidence_lines.append(compacted_line)
                            evidence_tokens += self.count_tokens(compacted_line) + 1
                            truncated_evidence = True
                            truncation_notes.append(f"Evidência compactada para caber no orçamento ({remaining_line_budget} tokens).")
                    else:
                        truncated_evidence = True
                        truncation_notes.append("Evidências secundárias omitidas por limite de orçamento de contexto.")
                    break

        # Priority 4 & 5: Conversation History allocation
        available_for_history = max(0, available_for_evidence_and_history - evidence_tokens)

        turn_groups = self._group_turns(recent_turns)
        included_groups: list[list[dict[str, str]]] = []
        history_tokens = 0
        history_turns_included = 0
        history_turns_removed = 0

        # Iterate from most recent turn group to oldest
        for index, group in enumerate(reversed(turn_groups)):
            group_tokens = sum(self.count_tokens(m.get("content", "")) + 4 for m in group)
            if history_tokens + group_tokens <= available_for_history:
                included_groups.append(group)
                history_tokens += group_tokens
                history_turns_included += len(group)
            else:
                # Cannot fit this group and older groups
                omitted_turns = sum(len(g) for g in list(reversed(turn_groups))[index:])
                history_turns_removed += omitted_turns
                removal_reason = (
                    f"Removido histórico mais antigo ({omitted_turns} mensagens) "
                    f"para respeitar o orçamento de tokens ({available_for_history} tokens disponíveis para histórico)."
                )
                break

        # Rebuild included turns in chronological order
        included_history_turns: list[dict[str, str]] = []
        for group in reversed(included_groups):
            included_history_turns.extend(group)

        # Construct final user payload
        if included_evidence_lines:
            user_payload = f"Pergunta do usuario: {effective_user_text}\n\nEvidencias de plugins:\n" + "\n".join(included_evidence_lines)
        else:
            user_payload = (
                f"Pergunta do usuario: {effective_user_text}\n\n"
                "Nao ha evidencias de plugins anexadas porque esta e uma resposta geral. "
                "Responda diretamente pelo seu conhecimento interno, sem mencionar falta de evidencias externas."
            )
        if feedback_block:
            user_payload += feedback_block

        # Construct messages
        messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
        messages.extend(included_history_turns)
        messages.append({"role": "user", "content": user_payload})

        # Calculate exact total tokens of assembled messages
        actual_messages_tokens = self.count_messages_tokens(messages)
        if actual_messages_tokens > total_ctx:
            overflow_applied = True
            truncation_notes.append("Ajuste de emergência aplicado ao payload do usuário para respeitar o limite de contexto.")
            allowed_payload_tokens = max(10, total_ctx - system_tokens - 10)
            user_payload = self.compact_text(user_payload, allowed_payload_tokens, reason="emergency_payload")
            messages[-1]["content"] = user_payload
            actual_messages_tokens = self.count_messages_tokens(messages)

        available_for_resp = max(0, total_ctx - actual_messages_tokens)
        reserved_response = min(reserved_response, available_for_resp)
        remaining_tokens = max(0, available_for_resp - reserved_response)

        budget = ContextBudget(
            total_ctx=total_ctx,
            system_tokens=system_tokens,
            question_tokens=question_tokens,
            evidence_tokens=evidence_tokens,
            history_tokens=history_tokens,
            safety_margin_tokens=safety_margin,
            reserved_response_tokens=reserved_response,
            remaining_tokens=remaining_tokens,
            history_turns_included=history_turns_included,
            history_turns_removed=history_turns_removed,
            truncated_evidence=truncated_evidence,
            overflow_fallback_applied=overflow_applied,
            removal_reason=removal_reason,
            truncation_notes=truncation_notes,
        )

        return messages, budget, reserved_response
