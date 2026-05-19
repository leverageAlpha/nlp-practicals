"""Corpus loading helpers."""

from __future__ import annotations

from pathlib import Path


def load_corpus(path: str | Path) -> str:
    """Load a text corpus from a single file or from all .txt files in a directory."""
    corpus_path = Path(path)
    if not corpus_path.exists():
        raise FileNotFoundError(f"Corpus path does not exist: {corpus_path}")

    if corpus_path.is_file():
        return corpus_path.read_text(encoding="utf-8-sig")

    files = sorted(corpus_path.glob("*.txt"))
    if not files:
        raise FileNotFoundError(f"No .txt files found in corpus directory: {corpus_path}")
    return "\n\n".join(file.read_text(encoding="utf-8-sig") for file in files)
