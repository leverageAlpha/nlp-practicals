"""Interfaz TUI interactiva con Textual."""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Button, DataTable, Footer, Header, Input, RichLog, Select, Static


class QuijoteTUI(App):
    """Aplicacion TUI para busqueda en el Quijote."""

    CSS = """
    Screen {
        background: #0b1220;
        color: #e6edf3;
    }

    Header {
        background: #0f172a;
        color: #dbeafe;
    }

    #hero {
        margin: 1 2 0 2;
        padding: 1 2;
        border: round #1d4ed8;
        background: #0f1b31;
        color: #cfe2ff;
    }

    #toolbar {
        height: auto;
        margin: 1 2;
        padding: 1;
        border: round #334155;
        background: #111827;
    }

    #toolbar_help {
        color: #bfdbfe;
        padding-bottom: 1;
    }

    #controls {
        height: auto;
    }

    #query {
        width: 100%;
        margin: 0 0 1 0;
        background: #0f172a;
        color: #e2e8f0;
        border: round #2563eb;
    }

    #query:focus {
        border: round #60a5fa;
    }

    #mode {
        width: 18;
        margin-right: 1;
    }

    #limit {
        width: 10;
        margin-right: 1;
    }

    #search {
        margin-right: 1;
    }

    #workspace {
        height: 1fr;
        margin: 0 2;
    }

    .pane {
        border: round #334155;
        background: #111827;
        padding: 1;
    }

    #results_pane {
        width: 1fr;
        margin-right: 1;
    }

    #preview_pane {
        width: 5fr;
        min-width: 60;
    }

    .pane_title {
        color: #93c5fd;
        text-style: bold;
        padding-bottom: 1;
    }

    #results_stats {
        color: #94a3b8;
        padding-bottom: 1;
    }

    #results {
        height: 1fr;
    }

    #preview {
        height: 1fr;
        border: round #1f2937;
        background: #0f172a;
        color: #e2e8f0;
        padding: 1;
    }

    #status {
        height: 1;
        margin: 0 2 1 2;
        color: #94a3b8;
    }
    """

    BINDINGS = [
        Binding("ctrl+c", "quit", "Salir"),
        Binding("q", "quit", "Salir"),
        Binding("f5", "search", "Buscar"),
        Binding("ctrl+l", "clear", "Limpiar"),
        Binding("ctrl+k", "focus_query", "Consulta"),
    ]

    def __init__(self, retriever, rag_engine=None) -> None:
        super().__init__()
        self.retriever = retriever
        self.rag_engine = rag_engine
        self.results_by_id: dict[str, tuple[float, object]] = {}

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        yield Static(
            "[b]Buscador Inteligente del Quijote[/b]  "
            "Recuperacion clasica, semantica y RAG en una sola interfaz.",
            id="hero",
        )

        with Vertical(id="toolbar"):
            yield Static(
                "Busca ideas o temas, no solo frases exactas. "
                "Ejemplos: 'molinos y gigantes', 'honor y caballeria', "
                "'relacion entre Sancho y Don Quijote'.",
                id="toolbar_help",
            )
            yield Input(
                placeholder="Consulta (ej: aventura de los molinos de viento)",
                id="query",
            )
            with Horizontal(id="controls"):
                yield Select(
                    [
                        ("Clasica", "classic"),
                        ("Semantica", "semantic"),
                        ("Hibrida", "hybrid"),
                        ("RAG", "rag"),
                    ],
                    value="classic",
                    id="mode",
                )
                yield Input(value="5", placeholder="limite", id="limit")
                yield Button("Buscar", id="search", variant="primary")
                yield Button("Limpiar", id="clear")

        with Horizontal(id="workspace"):
            with Vertical(id="results_pane", classes="pane"):
                yield Static("RESULTADOS", classes="pane_title")
                yield Static("Sin busqueda todavia", id="results_stats")
                yield DataTable(id="results")

            with Vertical(id="preview_pane", classes="pane"):
                yield Static("DETALLE", classes="pane_title")
                yield RichLog(
                    id="preview",
                    wrap=True,
                    auto_scroll=False,
                    highlight=False,
                    markup=False,
                )

        yield Static("Listo", id="status")
        yield Footer()

    def on_mount(self) -> None:
        table = self.query_one("#results", DataTable)
        table.zebra_stripes = True
        table.cursor_type = "row"
        table.add_columns("#", "Ubicacion", "Score", "Texto del chunk")

        self.query_one("#query", Input).focus()
        self._update_preview(
            "Selecciona un resultado para ver el texto completo del chunk.\n\n"
            "El indice semantico se precalienta al iniciar para evitar esperas en mitad de uso."
        )
        self._set_status(
            "Escribe una consulta tematica y pulsa F5 o Buscar. "
            "La busqueda semantica ya esta preparada al arrancar."
        )

    def action_focus_query(self) -> None:
        self.query_one("#query", Input).focus()

    def action_clear(self) -> None:
        self._clear_ui()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "search":
            self.action_search()
        elif event.button.id == "clear":
            self._clear_ui()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "query":
            self.action_search()

    def action_search(self) -> None:
        query = self.query_one("#query", Input).value.strip()
        mode = self.query_one("#mode", Select).value or "classic"
        limit_raw = self.query_one("#limit", Input).value.strip()

        if not query:
            self._set_status("Escribe una consulta antes de buscar.")
            self._update_preview("Consulta vacia.")
            return

        try:
            limit = max(1, min(20, int(limit_raw or "5")))
        except ValueError:
            limit = 5

        if mode in {"semantic", "hybrid", "rag"} and self.retriever.embedding_index is None:
            self._set_status("Preparando indice semantico...")
        else:
            self._set_status(f"Buscando en modo {mode}...")

        try:
            if mode == "rag":
                self._search_rag(query, limit)
                return

            if mode == "classic":
                results = self.retriever.retrieve_classic(query, limit=limit)
                label = "Clasica"
            elif mode == "semantic":
                results = self.retriever.retrieve_semantic(query, limit=limit)
                label = "Semantica"
            else:
                results = self.retriever.retrieve_hybrid(query, limit=limit)
                label = "Hibrida"

            self._populate_table(results)
            self._set_status(f"Busqueda completada ({len(results)} resultados).")
            self._show_first_result(results, label)
        except Exception as exc:  # pragma: no cover
            self._set_status("Error durante la busqueda.")
            self._update_preview(str(exc))

    def _search_rag(self, query: str, limit: int) -> None:
        if not self.rag_engine:
            self._update_preview("RAG deshabilitado en configuracion.")
            self._clear_table()
            self._set_status("RAG no disponible.")
            return

        if not self.rag_engine.check_connection():
            self._update_preview(
                "No hay conexion con Ollama.\n\n"
                f"Host configurado: {self.rag_engine.ollama_host}\n"
                f"Modelo configurado: {self.rag_engine.model}\n\n"
                "Comprueba que Ollama este activo y que el modelo este descargado.\n"
                "Ejemplo:\n"
                "  ollama serve\n"
                f"  ollama pull {self.rag_engine.model}"
            )
            self._clear_table()
            self._set_status("RAG sin conexion a Ollama.")
            return

        if self.retriever.embedding_index is None:
            self._set_status("Preparando indice semantico...")

        context = self.retriever.retrieve_hybrid(query, limit=limit)
        if not context:
            self._update_preview("No hay contexto suficiente para generar respuesta RAG.")
            self._set_status("RAG sin contexto recuperado.")
            return

        answer = self.rag_engine.generate_answer(query, context)
        self._populate_table(context)
        self._update_preview(answer)
        self._set_status("Respuesta RAG generada.")

    def _populate_table(self, results: list[tuple[float, object]]) -> None:
        table = self.query_one("#results", DataTable)
        stats = self.query_one("#results_stats", Static)
        self._clear_table()

        self.results_by_id.clear()
        for index, (score, chunk) in enumerate(results, 1):
            row_id = chunk.chunk_id
            self.results_by_id[row_id] = (score, chunk)

            fragment = chunk.text.replace("\n", " ")
            fragment = fragment[:110] + ("..." if len(fragment) > 110 else "")
            table.add_row(
                str(index),
                self._format_location(chunk),
                f"{score:.3f}" if score > 0 else "-",
                fragment,
                key=row_id,
            )

        stats.update(f"Resultados: {len(results)}")

    def _show_first_result(
        self,
        results: list[tuple[float, object]],
        mode_label: str,
    ) -> None:
        if not results:
            self._update_preview(f"Modo: {mode_label}\nNo se encontraron resultados.")
            return

        score, chunk = results[0]
        self._update_preview(self._format_chunk_detail(chunk, score, mode_label))

    def _clear_table(self) -> None:
        self.query_one("#results", DataTable).clear()

    def _clear_ui(self) -> None:
        self._clear_table()
        self.results_by_id.clear()
        self.query_one("#results_stats", Static).update("Sin busqueda todavia")
        self._update_preview("Resultados limpiados.")
        self._set_status("Interfaz limpiada.")

    def _set_status(self, message: str) -> None:
        self.query_one("#status", Static).update(message)

    def _update_preview(self, message: str) -> None:
        preview = self.query_one("#preview", RichLog)
        preview.clear()
        preview.write(message)

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        row_key = str(event.row_key.value)
        payload = self.results_by_id.get(row_key)
        if not payload:
            return

        score, chunk = payload
        self._update_preview(self._format_chunk_detail(chunk, score))

    @staticmethod
    def _format_location(chunk) -> str:
        location = f"Cap.{chunk.chapter}"
        if chunk.paragraph_num:
            location += f" {QuijoteTUI._format_paragraph_span(chunk)}"
        return location

    @staticmethod
    def _format_paragraph_span(chunk) -> str:
        start = chunk.paragraph_num or "?"
        end = chunk.end_paragraph_num or start
        if start == end:
            return f"P{start}"
        return f"P{start}-{end}"

    def _format_chunk_detail(
        self,
        chunk,
        score: float,
        mode_label: str | None = None,
    ) -> str:
        lines = [chunk.text, "", "---"]
        if mode_label:
            lines.append(f"Modo: {mode_label}")
        lines.append(f"Capitulo: {chunk.chapter} - {chunk.chapter_title}")
        lines.append(f"Parrafos: {self._format_paragraph_span(chunk)}")
        lines.append(f"Score: {score:.4f}" if score > 0 else "Score: -")
        return "\n".join(lines)
