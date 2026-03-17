from __future__ import annotations

import html
import re
import textwrap
import unicodedata
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from math import log
from pathlib import Path

import spacy
from bs4 import BeautifulSoup

HTML_PATH = Path(__file__).with_name("quijote.htm")
# Numero de resultados que devolvemos si el usuario no indica otro limite.
DEFAULT_LIMIT = 5


@dataclass(slots=True)
class Chunk:
    kind: str
    chapter: int
    title: str
    text: str
    terms: list[str]
    paragraph: int | None = None
    sentence: int | None = None
    weights: dict[str, float] | None = None


def clean_text(text: str) -> str:
    text = html.unescape(text)
    if "\u00c3" in text or "\u00e2" in text:
        try:
            text = text.encode("latin-1").decode("utf-8")
        except UnicodeError:
            pass
    return re.sub(r"\s+", " ", text).strip()


def normalize(text: str) -> str:
    text = clean_text(text).casefold()
    text = unicodedata.normalize("NFD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", text).strip()


@lru_cache(maxsize=1)
def get_nlp() -> spacy.Language:
    return spacy.load("es_core_news_lg", disable=["ner"])


def get_terms(span: spacy.tokens.Doc | spacy.tokens.Span) -> list[str]:
    terms = []
    for token in span:
        if token.is_space or token.is_punct or token.is_stop:
            continue
        # Usamos el lema para juntar variantes como "molino" y "molinos".
        term = normalize(token.lemma_ or token.text)
        if len(term) <= 1 or not any(char.isalpha() for char in term):
            continue
        terms.append(term)
    return terms


def load_chunks(path: Path = HTML_PATH) -> list[Chunk]:
    with path.open("r", encoding="utf-8", errors="ignore") as file:
        soup = BeautifulSoup(file.read(), "html.parser")

    paragraphs = []
    chapter = 0
    title = "Inicio"
    paragraph_number = 0

    for element in soup.find_all(["h2", "h3", "p"]):
        if element.name in {"h2", "h3"}:
            title = clean_text(element.get_text(" ", strip=True))
            chapter += 1
            continue

        text = clean_text(element.get_text(" ", strip=True))
        if not text:
            continue
        paragraph_number += 1
        paragraphs.append((chapter, title, paragraph_number, text))

    # Procesamos todos los parrafos de una vez con spaCy para no ir uno por uno.
    docs = list(get_nlp().pipe(text for _, _, _, text in paragraphs))
    chunks: list[Chunk] = []
    chapter_parts: list[str] = []
    chapter_terms: list[str] = []
    current_chapter: int | None = None
    current_title = ""

    def save_chapter() -> None:
        if current_chapter is None or not chapter_parts:
            return
        chunks.append(
            Chunk(
                kind="capitulo",
                chapter=current_chapter,
                title=current_title,
                text=" ".join(chapter_parts),
                terms=chapter_terms.copy(),
            )
        )

    for (chapter, title, paragraph_number, text), doc in zip(paragraphs, docs):
        if current_chapter is None:
            current_chapter = chapter
            current_title = title

        if chapter != current_chapter:
            save_chapter()
            current_chapter = chapter
            current_title = title
            chapter_parts = []
            chapter_terms = []

        paragraph_terms = get_terms(doc)
        chapter_parts.append(text)
        chapter_terms.extend(paragraph_terms)

        if paragraph_terms:
            chunks.append(
                Chunk(
                    kind="parrafo",
                    chapter=chapter,
                    title=title,
                    text=text,
                    terms=paragraph_terms,
                    paragraph=paragraph_number,
                )
            )

        sentence_number = 0
        for sentence in doc.sents:
            sentence_terms = get_terms(sentence)
            if not sentence_terms:
                continue
            sentence_number += 1
            chunks.append(
                Chunk(
                    kind="frase",
                    chapter=chapter,
                    title=title,
                    text=clean_text(sentence.text),
                    terms=sentence_terms,
                    paragraph=paragraph_number,
                    sentence=sentence_number,
                )
            )

    save_chapter()
    return chunks


def build_index(chunks: list[Chunk]) -> tuple[list[Chunk], dict[str, float]]:
    df = Counter()
    for chunk in chunks:
        df.update(set(chunk.terms))

    total = len(chunks) or 1
    idf = {term: log((1 + total) / (1 + freq)) + 1 for term, freq in df.items()}

    for chunk in chunks:
        tf = Counter(chunk.terms)
        size = sum(tf.values()) or 1
        # TF-IDF da mas peso a terminos frecuentes en el chunk pero raros en el corpus.
        chunk.weights = {term: (freq / size) * idf[term] for term, freq in tf.items()}

    return chunks, idf


def search(query: str, chunks: list[Chunk], idf: dict[str, float], limit: int) -> list[tuple[float, Chunk]]:
    query_terms = [term for term in get_terms(get_nlp()(query)) if term in idf]
    if not query_terms:
        return []

    tf = Counter(query_terms)
    size = sum(tf.values()) or 1
    query_weights = {term: (freq / size) * idf[term] for term, freq in tf.items()}

    results = []
    for chunk in chunks:
        if not chunk.weights:
            continue

        common = query_weights.keys() & chunk.weights.keys()
        if not common:
            continue

        # Sumamos los pesos TF-IDF compartidos entre la consulta y el chunk.
        score = sum(query_weights[term] * chunk.weights[term] for term in common)
        results.append((score, chunk))

    results.sort(key=lambda item: (-item[0], item[1].chapter, item[1].paragraph or 0))
    return results[:limit]


def format_results(query: str, results: list[tuple[float, Chunk]]) -> str:
    if not query.strip():
        return "Escribe una consulta no vacia."
    if not results:
        return f'No se han encontrado resultados para "{query}".'

    lines = [f'Resultados para "{query}":']
    for score, chunk in results:
        label = [chunk.kind.upper(), f"Cap. {chunk.chapter}"]
        if chunk.paragraph is not None:
            label.append(f"Parr. {chunk.paragraph}")
        if chunk.sentence is not None:
            label.append(f"Frase {chunk.sentence}")
        lines.append(f"\n[{' | '.join(label)}] {chunk.title} | score={score:.3f}")
        lines.append(textwrap.shorten(chunk.text, width=220, placeholder="..."))
    return "\n".join(lines)


def run_search(query: str, limit: int = DEFAULT_LIMIT) -> str:
    chunks = load_chunks()
    chunks, idf = build_index(chunks)
    results = search(query, chunks, idf, max(1, limit))
    return format_results(query, results)
