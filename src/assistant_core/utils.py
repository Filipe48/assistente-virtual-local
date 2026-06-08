from __future__ import annotations

import re
import unicodedata


STOPWORDS = {
    "a", "o", "os", "as", "de", "do", "da", "dos", "das", "em", "no", "na", "nos", "nas",
    "para", "por", "com", "sem", "sobre", "um", "uma", "e", "ou", "que", "como", "me", "eu",
}


def normalize_text(text: str) -> str:
    lowered = (text or "").strip().lower()
    lowered = unicodedata.normalize("NFD", lowered)
    lowered = "".join(char for char in lowered if unicodedata.category(char) != "Mn")
    lowered = re.sub(r"\s+", " ", lowered)
    return lowered.strip()


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for token in re.findall(r"[a-zA-Z0-9_./:-]+", normalize_text(text)):
        cleaned = token.rstrip(".,:;!?)]}")
        if cleaned:
            tokens.append(cleaned)
    return tokens


def keyword_terms(text: str, *, limit: int = 4) -> list[str]:
    terms: list[str] = []
    for token in tokenize(text):
        if token in STOPWORDS or len(token) < 3:
            continue
        if token not in terms:
            terms.append(token)
        if len(terms) >= limit:
            break
    return terms
