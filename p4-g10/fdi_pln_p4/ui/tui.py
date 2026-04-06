"""Interfaz TUI interactiva con Textual."""

from __future__ import annotations

from functools import partial
from time import monotonic

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.worker import Worker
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

    #panes {
        height: 1fr;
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
        self.activity_messages: list[str] = []
        self.search_in_flight = False
        self.last_worker: Worker | None = None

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

        with Vertical(id="workspace"):
            with Horizontal(id="panes"):
                with Vertical(id="results_pane", classes="pane"):
                    yield Static("RESULTADOS", classes="pane_title")
                    yield Static("", id="results_stats")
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
        self._append_activity("TUI lista. Puedes lanzar una consulta en cualquiera de los modos.")
        if self.retriever.embedding_index is None:
            self._append_activity(
                "Indice semantico pendiente: se cargara o regenerara cuando una busqueda lo necesite."
            )
        else:
            self._append_activity("Indice semantico disponible desde el arranque.")
        if self.rag_engine:
            self._append_activity(
                f"RAG habilitado con modelo '{self.rag_engine.model}' en {self.rag_engine.ollama_host}."
            )
        else:
            self._append_activity("RAG deshabilitado en esta sesion.")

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
        if self.search_in_flight:
            self._set_status("Ya hay una busqueda en curso.")
            return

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

        mode_label = self._mode_label(mode)
        self._set_busy(True)
        self._append_activity(f"Consulta recibida: '{query}' | modo={mode_label} | limite={limit}.")
        self._set_status(f"Iniciando busqueda {mode_label.lower()}...")
        self.last_worker = self.run_worker(
            partial(self._execute_search, query, mode, limit),
            thread=True,
            exclusive=True,
            group="search",
            description=f"search:{mode}",
        )

    def _execute_search(self, query: str, mode: str, limit: int) -> None:
        started_at = monotonic()
        try:
            if mode == "rag":
                self._execute_rag_search(query, limit, started_at)
                return

            label = self._mode_label(mode)
            if mode == "classic":
                self._worker_update(
                    "Lematizando consulta y calculando ranking TF-IDF sobre el corpus..."
                )
                results = self.retriever.retrieve_classic(query, limit=limit)
            elif mode == "semantic":
                if self.retriever.embedding_index is None:
                    self._worker_update(
                        "Cargando o construyendo embeddings del corpus para la busqueda semantica..."
                    )
                self._worker_update("Generando embedding de la consulta y comparando chunks...")
                results = self.retriever.retrieve_semantic(query, limit=limit)
            else:
                self._worker_update("Calculando ranking clasico sobre lemas relevantes...")
                if self.retriever.embedding_index is None:
                    self._worker_update(
                        "Construyendo indice semantico para combinar clasico y embeddings..."
                    )
                self._worker_update("Fusionando ranking clasico y similitud semantica...")
                results = self.retriever.retrieve_hybrid(query, limit=limit)

            elapsed = monotonic() - started_at
            self.call_from_thread(
                self._finish_search_results,
                query,
                label,
                results,
                elapsed,
                None,
            )
        except Exception as exc:  # pragma: no cover
            self.call_from_thread(self._finish_search_error, str(exc))

    def _execute_rag_search(self, query: str, limit: int, started_at: float) -> None:
        if not self.rag_engine:
            self.call_from_thread(
                self._finish_search_unavailable,
                "RAG deshabilitado en configuracion.",
                "RAG no disponible.",
            )
            return

        self._worker_update("Comprobando conexion con Ollama...")
        if not self.rag_engine.check_connection():
            self.call_from_thread(
                self._finish_search_unavailable,
                "No hay conexion con Ollama.\n\n"
                f"Host configurado: {self.rag_engine.ollama_host}\n"
                f"Modelo configurado: {self.rag_engine.model}\n\n"
                "Comprueba que Ollama este activo y que el modelo este descargado.\n"
                "Ejemplo:\n"
                "  ollama serve\n"
                f"  ollama pull {self.rag_engine.model}",
                "RAG sin conexion a Ollama.",
            )
            return

        if self.retriever.embedding_index is None:
            self._worker_update("Preparando embeddings del corpus para recuperar contexto...")

        self._worker_update("Recuperando contexto hibrido del Quijote...")
        context = self.retriever.retrieve_hybrid(query, limit=limit)
        if not context:
            self.call_from_thread(
                self._finish_search_unavailable,
                "No hay contexto suficiente para generar respuesta RAG.",
                "RAG sin contexto recuperado.",
            )
            return

        self._worker_update(
            f"Pensando el modelo '{self.rag_engine.model}' con el contexto recuperado..."
        )
        answer = self.rag_engine.generate_answer(query, context)
        elapsed = monotonic() - started_at
        self.call_from_thread(
            self._finish_search_results,
            query,
            "RAG",
            context,
            elapsed,
            answer,
        )

    def _populate_table(self, results: list[tuple[float, object]]) -> None:
        table = self.query_one("#results", DataTable)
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
        self.query_one("#results_stats", Static).update("")
        self._update_preview("Resultados limpiados.")
        self._set_status("Interfaz limpiada.")
        self._append_activity("Resultados y detalle limpiados por el usuario.")

    def _set_status(self, message: str) -> None:
        self.query_one("#status", Static).update(message)

    def _append_activity(self, message: str) -> None:
        self.activity_messages.append(message)

    def _update_preview(self, message: str) -> None:
        preview = self.query_one("#preview", RichLog)
        preview.clear()
        preview.write(message)

    def _worker_update(self, message: str) -> None:
        self.call_from_thread(self._append_activity, message)
        self.call_from_thread(self._set_status, message)

    def _set_busy(self, busy: bool) -> None:
        self.search_in_flight = busy
        self.query_one("#query", Input).disabled = busy
        self.query_one("#mode", Select).disabled = busy
        self.query_one("#limit", Input).disabled = busy
        self.query_one("#search", Button).disabled = busy
        self.query_one("#clear", Button).disabled = busy

    def _finish_search_results(
        self,
        query: str,
        mode_label: str,
        results: list[tuple[float, object]],
        elapsed: float,
        preview_override: str | None,
    ) -> None:
        self._populate_table(results)
        if preview_override is not None:
            self._update_preview(preview_override)
        else:
            self._show_first_result(results, mode_label)

        self._set_status(f"{mode_label} completada en {elapsed:.2f}s ({len(results)} resultados).")
        self._append_activity(
            f"{mode_label} finalizada: {len(results)} resultados en {elapsed:.2f}s."
        )
        self._set_busy(False)

    def _finish_search_unavailable(self, preview: str, status: str) -> None:
        self._clear_table()
        self.query_one("#results_stats", Static).update("Sin resultados")
        self._update_preview(preview)
        self._set_status(status)
        self._append_activity(status)
        self._set_busy(False)

    def _finish_search_error(self, error: str) -> None:
        self._set_status("Error durante la busqueda.")
        self._update_preview(error)
        self._append_activity(f"Error durante la busqueda: {error}")
        self._set_busy(False)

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

    @staticmethod
    def _mode_label(mode: str) -> str:
        labels = {
            "classic": "Clasica",
            "semantic": "Semantica",
            "hybrid": "Hibrida",
            "rag": "RAG",
        }
        return labels.get(mode, mode)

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
