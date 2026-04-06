from __future__ import annotations

from enum import StrEnum

DEFAULT_LIMIT = 5


class SearchMethod(StrEnum):
    EMBEDDINGS = "embeddings"
    TFIDF = "tfidf"
