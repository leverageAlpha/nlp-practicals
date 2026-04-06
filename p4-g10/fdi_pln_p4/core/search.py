from __future__ import annotations

import textwrap
from functools import lru_cache

from ..config import settings
from .common import DEFAULT_LIMIT, SearchMethod
from .indexing import TFIDFIndex
from .preprocessing import Chunk, get_nlp, get_terms, load_and_process


@lru_cache(maxsize=1)
def get_search_data() -> tuple[tuple[Chunk, ...], TFIDFIndex]:
    chunks = load_and_process(
        settings.resolve_html_path(),
        chunk_size=settings.chunk_size,
        overlap=settings.chunk_overlap,
    )
    index = TFIDFIndex(chunks)
    return tuple(chunks), index


def search_tfidf(
    query: str,
    chunks: tuple[Chunk, ...],
    index: TFIDFIndex,
    limit: int,
) -> list[tuple[float, Chunk]]:
    query_terms = get_terms(get_nlp()(query))
    if not query_terms:
        return []

    query_weights = index.get_chunk_weights(query_terms)
    results: list[tuple[float, Chunk]] = []

    for chunk in chunks:
        if not chunk.weights:
            continue

        common_terms = set(query_weights) & set(chunk.weights)
        if not common_terms:
            continue

        score = sum(query_weights[term] * chunk.weights[term] for term in common_terms)
        results.append((score, chunk))

    results.sort(
        key=lambda item: (
            -item[0],
            item[1].chapter,
            item[1].paragraph_num or 0,
        )
    )
    return results[:limit]


def search(
    query: str,
    chunks: tuple[Chunk, ...],
    index: TFIDFIndex,
    limit: int,
    method: SearchMethod = SearchMethod.TFIDF,
) -> list[tuple[float, Chunk]]:
    if method == SearchMethod.TFIDF:
        return search_tfidf(query, chunks, index, limit)
    return []


def format_results(
    query: str,
    results: list[tuple[float, Chunk]],
    method: SearchMethod,
) -> str:
    if not query.strip():
        return "Escribe una consulta no vacia."
    if not results:
        return f'No se han encontrado resultados para "{query}".'

    lines = [f'Resultados para "{query}" ({method.value}):']
    for score, chunk in results:
        location = [f"Cap. {chunk.chapter}"]
        if chunk.paragraph_num is not None:
            paragraph_end = chunk.end_paragraph_num or chunk.paragraph_num
            if paragraph_end == chunk.paragraph_num:
                location.append(f"Parr. {chunk.paragraph_num}")
            else:
                location.append(f"Parr. {chunk.paragraph_num}-{paragraph_end}")

        lines.append(
            f"\n[CHUNK | {' | '.join(location)}] {chunk.chapter_title} | score={score:.3f}"
        )
        lines.append(
            textwrap.shorten(
                chunk.text.replace("\n", " "), width=220, placeholder="..."
            )
        )

    return "\n".join(lines)


def run_search(
    query: str,
    limit: int = DEFAULT_LIMIT,
    method: SearchMethod = SearchMethod.TFIDF,
) -> str:
    if not query.strip():
        return format_results(query, [], method)

    chunks, index = get_search_data()
    results = search(query, chunks, index, max(1, limit), method=method)
    return format_results(query, results, method)
