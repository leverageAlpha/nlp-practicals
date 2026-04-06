"""Punto de entrada de la aplicacion.

La ejecucion principal abre directamente la TUI.
"""

from __future__ import annotations

import sys

from loguru import logger

from .config import settings
from .core.preprocessing import load_and_process
from .core.rag import RAGEngine
from .core.retriever import Retriever
from .ui import run_tui


def _configure_logging() -> None:
    logger.remove()
    logger.add(
        sys.stderr,
        level=settings.log_level,
        format=(
            "<level>{level: <8}</level> | <cyan>{name}</cyan>:"
            "<cyan>{function}</cyan> - <level>{message}</level>"
        ),
    )


def _build_runtime() -> tuple[Retriever, RAGEngine | None]:
    html_path = settings.resolve_html_path()

    chunks = load_and_process(
        html_path,
        chunk_size=settings.chunk_size,
        overlap=settings.chunk_overlap,
    )

    retriever = Retriever(
        chunks,
        embedding_cache_dir=settings.data_dir,
    )
    logger.info("Precalculando indice semantico al iniciar la aplicacion...")
    if retriever.warmup_semantic_index():
        logger.info("Indice semantico listo para usar.")
    else:
        logger.warning(
            "No se pudo precalentar el indice semantico. "
            "La app seguira operativa e intentara cargarlo cuando sea necesario."
        )

    rag_engine: RAGEngine | None = None
    if settings.rag_enabled:
        rag_engine = RAGEngine(
            model=settings.rag_model,
            ollama_host=settings.ollama_host,
            max_context_chars=settings.rag_max_context,
        )

    return retriever, rag_engine


def main() -> None:
    """Arranca la aplicacion en modo TUI."""
    _configure_logging()
    try:
        retriever, rag_engine = _build_runtime()
        run_tui(retriever, rag_engine)
    except Exception as exc:  # pragma: no cover
        logger.error(str(exc))
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
