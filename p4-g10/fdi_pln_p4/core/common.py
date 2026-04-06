from __future__ import annotations

from enum import StrEnum

DEFAULT_LIMIT = 5


class SearchMethod(StrEnum):
    TFIDF = "tfidf"
    SEMANTIC = "semantic"
    HYBRID = "hybrid"
