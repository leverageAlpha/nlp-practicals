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

import numpy as np
import spacy
from bs4 import BeautifulSoup
from numpy.typing import NDArray

from .common import DEFAULT_LIMIT, SearchMethod

HTML_PATH = Path(__file__).resolve().parent.parent / "data" / "quijote.htm"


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
    embedding: NDArray[np.float32] | None = None
    embedding_norm: float = 0.0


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
    nlp = spacy.load("es_core_news_lg", disable=["ner", "parser"])
    if "sentencizer" not in nlp.pipe_names and "senter" not in nlp.pipe_names:
        nlp.add_pipe("sentencizer")
    return nlp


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


def get_token_vector_stats(
    span: spacy.tokens.Doc | spacy.tokens.Span,
) -> tuple[NDArray[np.float32] | None, int]:
    vector_sum: NDArray[np.float32] | None = None
    count = 0

    for token in span:
        if token.is_space or token.is_punct or not token.has_vector:
            continue
        if vector_sum is None:
            vector_sum = np.zeros(token.vector.shape, dtype=np.float32)
        vector_sum += token.vector
        count += 1

    return vector_sum, count


def mean_embedding(
    vector_sum: NDArray[np.float32] | None,
    count: int,
) -> NDArray[np.float32] | None:
    if vector_sum is None or count == 0:
        return None
    return (vector_sum / count).astype(np.float32, copy=False)


def get_embedding(
    span: spacy.tokens.Doc | spacy.tokens.Span,
) -> NDArray[np.float32] | None:
    vector_sum, count = get_token_vector_stats(span)
    return mean_embedding(vector_sum, count)


def vector_norm(embedding: NDArray[np.float32] | None) -> float:
    if embedding is None:
        return 0.0
    return float(np.linalg.norm(embedding))


def cosine_similarity(
    left: NDArray[np.float32],
    right: NDArray[np.float32],
    *,
    left_norm: float | None = None,
    right_norm: float | None = None,
) -> float:
    left_norm = vector_norm(left) if left_norm is None else left_norm
    right_norm = vector_norm(right) if right_norm is None else right_norm
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return float(np.dot(left, right) / (left_norm * right_norm))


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
    docs = list(get_nlp().pipe((text for _, _, _, text in paragraphs), batch_size=64))
    chunks: list[Chunk] = []
    chapter_parts: list[str] = []
    chapter_terms: list[str] = []
    chapter_vector_sum: NDArray[np.float32] | None = None
    chapter_vector_count = 0
    current_chapter: int | None = None
    current_title = ""

    def save_chapter() -> None:
        if current_chapter is None or not chapter_parts:
            return
        chapter_embedding = mean_embedding(chapter_vector_sum, chapter_vector_count)
        chunks.append(
            Chunk(
                kind="capitulo",
                chapter=current_chapter,
                title=current_title,
                text=" ".join(chapter_parts),
                terms=chapter_terms.copy(),
                embedding=chapter_embedding,
                embedding_norm=vector_norm(chapter_embedding),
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
            chapter_vector_sum = None
            chapter_vector_count = 0

        paragraph_terms = get_terms(doc)
        paragraph_vector_sum, paragraph_vector_count = get_token_vector_stats(doc)
        paragraph_embedding = mean_embedding(
            paragraph_vector_sum, paragraph_vector_count
        )
        chapter_parts.append(text)
        chapter_terms.extend(paragraph_terms)
        if paragraph_vector_sum is not None and paragraph_vector_count:
            if chapter_vector_sum is None:
                chapter_vector_sum = paragraph_vector_sum.copy()
            else:
                chapter_vector_sum += paragraph_vector_sum
            chapter_vector_count += paragraph_vector_count

        if paragraph_terms or paragraph_embedding is not None:
            chunks.append(
                Chunk(
                    kind="parrafo",
                    chapter=chapter,
                    title=title,
                    text=text,
                    terms=paragraph_terms,
                    paragraph=paragraph_number,
                    embedding=paragraph_embedding,
                    embedding_norm=vector_norm(paragraph_embedding),
                )
            )

        sentence_number = 0
        for sentence in doc.sents:
            sentence_terms = get_terms(sentence)
            sentence_embedding = get_embedding(sentence)
            if not sentence_terms and sentence_embedding is None:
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
                    embedding=sentence_embedding,
                    embedding_norm=vector_norm(sentence_embedding),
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


@lru_cache(maxsize=1)
def get_search_data() -> tuple[tuple[Chunk, ...], tuple[Chunk, ...], dict[str, float]]:
    chunks, idf = build_index(load_chunks())
    all_chunks = tuple(chunks)
    paragraph_chunks = tuple(chunk for chunk in all_chunks if chunk.kind == "parrafo")
    return all_chunks, paragraph_chunks, idf


def search_tfidf(
    query: str,
    chunks: tuple[Chunk, ...],
    idf: dict[str, float],
    limit: int,
) -> list[tuple[float, Chunk]]:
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


def search_embeddings(
    query: str, chunks: tuple[Chunk, ...], limit: int
) -> list[tuple[float, Chunk]]:
    query_embedding = get_embedding(get_nlp()(query))
    query_norm = vector_norm(query_embedding)
    if query_embedding is None or query_norm == 0.0:
        return []

    results = []
    for chunk in chunks:
        if chunk.embedding is None or chunk.embedding_norm == 0.0:
            continue
        score = cosine_similarity(
            query_embedding,
            chunk.embedding,
            left_norm=query_norm,
            right_norm=chunk.embedding_norm,
        )
        results.append((score, chunk))

    results.sort(key=lambda item: (-item[0], item[1].chapter, item[1].paragraph or 0))
    return results[:limit]


def search(
    query: str,
    chunks: tuple[Chunk, ...],
    idf: dict[str, float],
    limit: int,
    method: SearchMethod = SearchMethod.EMBEDDINGS,
) -> list[tuple[float, Chunk]]:
    if method == SearchMethod.TFIDF:
        return search_tfidf(query, chunks, idf, limit)
    return search_embeddings(query, chunks, limit)


def format_results(
    query: str,
    results: list[tuple[float, Chunk]],
    method: SearchMethod,
) -> str:
    if not query.strip():
        return "Escribe una consulta no vacia."
    if not results:
        return f'No se han encontrado resultados para "{query}".'

    metric = "similitud" if method == SearchMethod.EMBEDDINGS else "score"
    lines = [f'Resultados para "{query}" ({method.value}):']
    for score, chunk in results:
        label = [chunk.kind.upper(), f"Cap. {chunk.chapter}"]
        if chunk.paragraph is not None:
            label.append(f"Parr. {chunk.paragraph}")
        if chunk.sentence is not None:
            label.append(f"Frase {chunk.sentence}")
        lines.append(f"\n[{' | '.join(label)}] {chunk.title} | {metric}={score:.3f}")
        lines.append(textwrap.shorten(chunk.text, width=220, placeholder="..."))
    return "\n".join(lines)


def run_search(
    query: str,
    limit: int = DEFAULT_LIMIT,
    method: SearchMethod = SearchMethod.EMBEDDINGS,
) -> str:
    if not query.strip():
        return format_results(query, [], method)
    all_chunks, paragraph_chunks, idf = get_search_data()
    chunks = paragraph_chunks if method == SearchMethod.EMBEDDINGS else all_chunks
    results = search(query, chunks, idf, max(1, limit), method=method)
    return format_results(query, results, method)
