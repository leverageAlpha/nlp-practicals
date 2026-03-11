from __future__ import annotations

import argparse
import re
import textwrap
import unicodedata
from collections import Counter
from dataclasses import dataclass
from math import log, sqrt
from pathlib import Path

from bs4 import BeautifulSoup
from textual import on
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, Footer, Header, Input, RichLog, Static

HTML_PATH = Path(__file__).with_name("quijote.htm")
DEFAULT_LIMIT = 5
TOKEN_PATTERN = re.compile(r"\w+", re.UNICODE)


@dataclass(slots=True)
class PassageMatch:
    paragraph_number: int
    text: str
    score: float


@dataclass(slots=True)
class IndexedPassage:
    paragraph_number: int
    text: str
    normalized_text: str
    weights: dict[str, float]
    vector_norm: float


@dataclass(slots=True)
class TfidfIndex:
    passages: list[IndexedPassage]
    idf: dict[str, float]


def normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text.casefold())
    without_marks = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", without_marks).strip()


def tokenize(text: str) -> list[str]:
    return [token for token in TOKEN_PATTERN.findall(normalize_text(text)) if len(token) > 1]


def load_paragraphs(html_path: Path = HTML_PATH) -> list[str]:
    with html_path.open("r", encoding="utf-8") as html_file:
        soup = BeautifulSoup(html_file.read(), "html.parser")

    paragraphs: list[str] = []
    for paragraph in soup.find_all("p"):
        text = paragraph.get_text(" ", strip=True)
        text = re.sub(r"\s+", " ", text).strip()
        if text:
            paragraphs.append(text)

    return paragraphs


def build_tfidf_index(paragraphs: list[str]) -> TfidfIndex:
    tokenized_paragraphs = [tokenize(paragraph) for paragraph in paragraphs]
    document_frequency: Counter[str] = Counter()

    for tokens in tokenized_paragraphs:
        document_frequency.update(set(tokens))

    total_documents = len(paragraphs)
    idf = {
        term: log((1 + total_documents) / (1 + frequency)) + 1
        for term, frequency in document_frequency.items()
    }

    passages: list[IndexedPassage] = []
    for paragraph_number, (paragraph, tokens) in enumerate(zip(paragraphs, tokenized_paragraphs), start=1):
        term_frequency = Counter(tokens)
        token_count = sum(term_frequency.values()) or 1
        weights = {
            term: (frequency / token_count) * idf[term]
            for term, frequency in term_frequency.items()
        }
        vector_norm = sqrt(sum(weight * weight for weight in weights.values()))
        passages.append(
            IndexedPassage(
                paragraph_number=paragraph_number,
                text=paragraph,
                normalized_text=normalize_text(paragraph),
                weights=weights,
                vector_norm=vector_norm,
            )
        )

    return TfidfIndex(passages=passages, idf=idf)


def lexical_fallback(query: str, index: TfidfIndex, limit: int) -> list[PassageMatch]:
    normalized_query = normalize_text(query)
    if not normalized_query:
        return []

    query_terms = [term for term in normalized_query.split() if len(term) > 1]
    matches: list[PassageMatch] = []

    for passage in index.passages:
        has_exact_match = normalized_query in passage.normalized_text

        if has_exact_match:
            score = 1.0 + passage.normalized_text.count(normalized_query)
        else:
            if not query_terms or not all(term in passage.normalized_text for term in query_terms):
                continue
            score = float(sum(passage.normalized_text.count(term) for term in query_terms))

        matches.append(PassageMatch(passage.paragraph_number, passage.text, score))

    matches.sort(key=lambda match: (-match.score, match.paragraph_number))
    return matches[:limit]


def search_passages(query: str, index: TfidfIndex, limit: int = DEFAULT_LIMIT) -> list[PassageMatch]:
    normalized_query = normalize_text(query)
    if not normalized_query:
        return []

    query_terms = [term for term in tokenize(query) if term in index.idf]
    if not query_terms:
        return lexical_fallback(query, index, limit)

    query_frequency = Counter(query_terms)
    query_length = sum(query_frequency.values()) or 1
    query_weights = {
        term: (frequency / query_length) * index.idf[term]
        for term, frequency in query_frequency.items()
    }
    query_norm = sqrt(sum(weight * weight for weight in query_weights.values()))

    if query_norm == 0:
        return lexical_fallback(query, index, limit)

    matches: list[PassageMatch] = []
    for passage in index.passages:
        shared_terms = query_weights.keys() & passage.weights.keys()
        if not shared_terms or passage.vector_norm == 0:
            continue

        dot_product = sum(query_weights[term] * passage.weights[term] for term in shared_terms)
        score = dot_product / (query_norm * passage.vector_norm)

        # Pequeno bonus a la coincidencia literal para desempatar resultados cercanos.
        if normalized_query in passage.normalized_text:
            score += 0.15

        matches.append(PassageMatch(passage.paragraph_number, passage.text, score))

    if not matches:
        return lexical_fallback(query, index, limit)

    matches.sort(key=lambda match: (-match.score, match.paragraph_number))
    return matches[:limit]


def format_terminal_results(query: str, matches: list[PassageMatch]) -> str:
    if not query.strip():
        return "Escribe una consulta no vacia."

    if not matches:
        return f'No se han encontrado pasajes para "{query}".'

    blocks = [f'Se han encontrado {len(matches)} pasajes para "{query}":']
    for match in matches:
        blocks.append(
            "\n".join(
                [
                    f"[Parrafo {match.paragraph_number}]",
                    textwrap.fill(match.text, width=100),
                ]
            )
        )

    return "\n\n".join(blocks)


class QuijoteSearchApp(App[None]):
    TITLE = "Buscador de Pasajes"
    SUB_TITLE = "Don Quijote de la Mancha"
    CSS = """
    Screen {
        layout: vertical;
    }

    #body {
        height: 1fr;
        padding: 1 2;
    }

    #intro {
        margin-bottom: 1;
    }

    #controls {
        height: auto;
        margin-bottom: 1;
    }

    #query {
        width: 1fr;
        margin-right: 1;
    }

    Button {
        margin-right: 1;
    }

    #results {
        height: 1fr;
        border: round $accent;
        padding: 1;
    }
    """

    def __init__(self, index: TfidfIndex, limit: int = DEFAULT_LIMIT) -> None:
        super().__init__()
        self.index = index
        self.limit = limit

    def compose(self) -> ComposeResult:
        yield Header()
        with Vertical(id="body"):
            yield Static(
                "Escribe una frase o varias palabras para localizar pasajes del Quijote con ranking TF-IDF. "
                "Pulsa Enter para buscar.",
                id="intro",
            )
            with Horizontal(id="controls"):
                yield Input(placeholder="Ej. insula Barataria", id="query")
                yield Button("Buscar", id="search", variant="primary")
                yield Button("Limpiar", id="clear")
            yield RichLog(id="results", wrap=True, markup=False, highlight=False)
        yield Footer()

    def on_mount(self) -> None:
        self.query_one(Input).focus()
        results = self.query_one(RichLog)
        results.write("Buscador listo. Introduce una consulta.")

    @on(Input.Submitted, "#query")
    def search_from_input(self, event: Input.Submitted) -> None:
        self.run_search(event.value)

    @on(Button.Pressed, "#search")
    def search_from_button(self) -> None:
        query = self.query_one("#query", Input).value
        self.run_search(query)

    @on(Button.Pressed, "#clear")
    def clear_results(self) -> None:
        self.query_one("#query", Input).value = ""
        results = self.query_one(RichLog)
        results.clear()
        results.write("Resultados limpiados.")
        self.query_one(Input).focus()

    def run_search(self, query: str) -> None:
        results = self.query_one(RichLog)
        results.clear()

        matches = search_passages(query, self.index, limit=self.limit)
        report = format_terminal_results(query, matches)
        for line in report.splitlines():
            results.write(line)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Buscador de pasajes de Don Quijote de la Mancha con interfaz Textual."
    )
    parser.add_argument(
        "query",
        nargs="?",
        help="Consulta opcional. Si se indica, devuelve resultados por stdout sin abrir la interfaz.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help=f"Numero maximo de pasajes devueltos. Por defecto: {DEFAULT_LIMIT}.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    paragraphs = load_paragraphs()
    index = build_tfidf_index(paragraphs)
    limit = max(1, args.limit)

    if args.query:
        matches = search_passages(args.query, index, limit=limit)
        print(format_terminal_results(args.query, matches))
        return

    QuijoteSearchApp(index=index, limit=limit).run()


if __name__ == "__main__":
    main()
