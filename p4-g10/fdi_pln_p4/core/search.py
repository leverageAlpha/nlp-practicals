from __future__ import annotations

import textwrap
from functools import lru_cache

from ..config import settings
from .common import DEFAULT_LIMIT, SearchMethod
from .preprocessing import Chunk, load_and_process
from .retriever import Retriever


@lru_cache(maxsize=1)
def get_search_runtime() -> tuple[tuple[Chunk, ...], Retriever]:
    chunks = load_and_process(
        settings.resolve_html_path(),
        chunk_size=settings.chunk_size,
        overlap=settings.chunk_overlap,
    )
    retriever = Retriever(
        chunks,
        embedding_cache_dir=settings.data_dir,
    )
    return tuple(chunks), retriever


def search(
    query: str,
    retriever: Retriever,
    limit: int,
    method: SearchMethod = SearchMethod.TFIDF,
) -> list[tuple[float, Chunk]]:
    if method == SearchMethod.TFIDF:
        return retriever.retrieve_classic(query, limit=limit)
    if method == SearchMethod.SEMANTIC:
        return retriever.retrieve_semantic(query, limit=limit)
    if method == SearchMethod.HYBRID:
        return retriever.retrieve_hybrid(query, limit=limit)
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

    try:
        _, retriever = get_search_runtime()
        results = search(query, retriever, max(1, limit), method=method)
    except RuntimeError as exc:
        return str(exc)

    return format_results(query, results, method)
