"""Módulo UI: interfaces de usuario."""

from __future__ import annotations

from .tui import QuijoteTUI


def run_tui(retriever, rag_engine=None) -> None:
    """Ejecuta la interfaz TUI interactiva."""
    app = QuijoteTUI(retriever=retriever, rag_engine=rag_engine)
    app.run()
