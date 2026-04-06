"""Modulo de preprocesamiento de texto.

Gestiona la carga del HTML del Quijote, tokenizacion, normalizacion,
y creacion de chunks de texto con overlap para indexing.
"""

from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import spacy
from bs4 import BeautifulSoup
from loguru import logger
from nltk.corpus import stopwords

# Intenta cargar stopwords, si no existen las descarga.
try:
    STOPWORDS = set(stopwords.words("spanish"))
except LookupError:
    import nltk

    nltk.download("stopwords")
    STOPWORDS = set(stopwords.words("spanish"))


@dataclass(slots=True)
class Chunk:
    """Representa un fragmento de texto con sus metadatos y analisis."""

    kind: str
    chapter: int
    chapter_title: str
    text: str
    normalized_text: str
    terms: list[str]
    chunk_id: str
    paragraph_num: int | None = None
    end_paragraph_num: int | None = None
    weights: dict[str, float] = field(default_factory=dict)
    embedding: list[float] = field(default_factory=list)

    def __hash__(self) -> int:
        return hash(self.chunk_id)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Chunk):
            return False
        return self.chunk_id == other.chunk_id


def clean_text(text: str) -> str:
    """Limpia el texto: desescapa HTML y normaliza espacios."""
    text = html.unescape(text)
    if "\u00c3" in text or "\u00e2" in text:
        try:
            text = text.encode("latin-1").decode("utf-8")
        except (UnicodeError, AttributeError):
            pass
    return re.sub(r"\s+", " ", text).strip()


def normalize(text: str) -> str:
    """Normaliza texto: casefold, sin tildes y con espacios compactos."""
    text = clean_text(text).casefold()
    text = unicodedata.normalize("NFD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", text).strip()


@lru_cache(maxsize=1)
def get_nlp() -> spacy.Language:
    """Carga el modelo de spaCy una sola vez."""
    candidates = (
        "es_core_news_lg",
        "es_core_news_md",
        "es_core_news_sm",
    )
    for model_name in candidates:
        try:
            logger.debug(f"Cargando modelo spaCy {model_name}")
            return spacy.load(model_name, disable=["ner", "parser"])
        except OSError:
            continue

    raise RuntimeError(
        "No se encontro ningun modelo spaCy en espanol. "
        "Instala al menos uno con "
        "`python -m spacy download es_core_news_lg`."
    )


def get_terms(doc: spacy.tokens.Doc | spacy.tokens.Span) -> list[str]:
    """Extrae terminos lematizados sin stopwords ni puntuacion."""
    terms: list[str] = []
    for token in doc:
        if token.is_space or token.is_punct or token.is_stop or token.text in STOPWORDS:
            continue
        term = normalize(token.lemma_ or token.text)
        if len(term) <= 1 or not any(char.isalpha() for char in term):
            continue
        terms.append(term)
    return terms


def load_html(path: Path) -> str:
    """Carga el contenido HTML del archivo."""
    logger.debug(f"Cargando HTML desde {path}")
    with path.open("r", encoding="utf-8", errors="ignore") as file:
        return file.read()


def parse_html(html_content: str) -> list[tuple[int, str, int, str]]:
    """Parsea HTML y extrae tuplas (chapter, title, paragraph_num, text)."""
    soup = BeautifulSoup(html_content, "html.parser")

    items: list[tuple[int, str, int, str]] = []
    chapter = 0
    title = "Inicio"
    paragraph_num = 0

    for element in soup.find_all(["h2", "h3", "p"]):
        if element.name in {"h2", "h3"}:
            title = clean_text(element.get_text(" ", strip=True))
            chapter += 1
            paragraph_num = 0
            logger.debug(f"Capitulo {chapter}: {title}")
            continue

        text = clean_text(element.get_text(" ", strip=True))
        if not text:
            continue

        paragraph_num += 1
        items.append((chapter, title, paragraph_num, text))

    return items


def create_chunks(
    paragraphs: list[tuple[int, str]],
    chapter: int,
    chapter_title: str,
    chunk_size: int = 300,
    overlap: int = 50,
) -> list[Chunk]:
    """Crea chunks por capitulo con overlap real entre parrafos."""
    if chunk_size <= 0:
        raise ValueError("chunk_size debe ser mayor que 0")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap debe estar entre 0 y chunk_size - 1")

    tokens: list[tuple[str, int]] = []
    for paragraph_num, text in paragraphs:
        words = text.split()
        tokens.extend((word, paragraph_num) for word in words)

    if not tokens:
        return []

    chunks: list[Chunk] = []
    step = chunk_size - overlap

    for index in range(0, len(tokens), step):
        window = tokens[index : index + chunk_size]
        if not window:
            break

        if chunks and len(window) < max(30, chunk_size // 4):
            break

        chunk_text = _window_to_text(window)
        start_paragraph = window[0][1]
        end_paragraph = window[-1][1]
        normalized = normalize(chunk_text)
        terms = get_terms(get_nlp()(chunk_text))

        chunk_idx = index // step
        chunks.append(
            Chunk(
                kind="chunk",
                chapter=chapter,
                chapter_title=chapter_title,
                text=chunk_text,
                normalized_text=normalized,
                terms=terms,
                chunk_id=f"ch{chapter:03d}_p{start_paragraph:04d}_{chunk_idx:03d}",
                paragraph_num=start_paragraph,
                end_paragraph_num=end_paragraph,
            )
        )

    return chunks


def _window_to_text(window: list[tuple[str, int]]) -> str:
    """Reconstruye el texto de un chunk manteniendo los cortes de parrafo."""
    parts: list[str] = []
    current_paragraph: int | None = None
    current_words: list[str] = []

    for word, paragraph_num in window:
        if current_paragraph is None:
            current_paragraph = paragraph_num

        if paragraph_num != current_paragraph:
            if current_words:
                parts.append(" ".join(current_words))
            current_words = [word]
            current_paragraph = paragraph_num
            continue

        current_words.append(word)

    if current_words:
        parts.append(" ".join(current_words))

    return "\n\n".join(part for part in parts if part)


def load_and_process(
    html_path: Path,
    chunk_size: int = 300,
    overlap: int = 50,
) -> list[Chunk]:
    """Carga HTML, parsea y crea chunks con las especificaciones."""
    logger.info(f"Procesando Quijote desde {html_path}")
    html_content = load_html(html_path)
    items = parse_html(html_content)

    logger.info(f"Encontrados {len(items)} parrafos")

    chapter_map: dict[int, tuple[str, list[tuple[int, str]]]] = {}
    for chapter, title, para_num, text in items:
        if chapter not in chapter_map:
            chapter_map[chapter] = (title, [])
        chapter_map[chapter][1].append((para_num, text))

    all_chunks: list[Chunk] = []
    for chapter in sorted(chapter_map):
        title, paragraphs = chapter_map[chapter]
        all_chunks.extend(
            create_chunks(
                paragraphs=paragraphs,
                chapter=chapter,
                chapter_title=title,
                chunk_size=chunk_size,
                overlap=overlap,
            )
        )

    logger.info(
        f"Creados {len(all_chunks)} chunks (size={chunk_size}, overlap={overlap})"
    )
    return all_chunks
