"""Modulo RAG (Retrieval Augmented Generation)."""

from __future__ import annotations

from time import monotonic

import ollama
from loguru import logger


class RAGEngine:
    """Motor de RAG que usa un modelo local en Ollama."""

    def __init__(
        self,
        model: str = "qwen3:4b",
        ollama_host: str = "http://localhost:11434",
        max_context_chars: int = 4000,
        connection_timeout: float = 2.0,
    ) -> None:
        self.model = model
        self.ollama_host = ollama_host
        self.max_context_chars = max_context_chars
        self.client = ollama.Client(host=ollama_host, timeout=None)
        self.probe_client = ollama.Client(host=ollama_host, timeout=connection_timeout)
        self._connection_ok: bool | None = None
        self._checked_at = 0.0
        self._check_ttl = 15.0

    def check_connection(self, force: bool = False) -> bool:
        """Verifica si Ollama esta disponible con cache corta."""
        now = monotonic()
        if (
            not force
            and self._connection_ok is not None
            and now - self._checked_at < self._check_ttl
        ):
            return self._connection_ok

        try:
            self.probe_client.list()
            self._connection_ok = True
        except Exception as exc:
            logger.warning(f"No se puede conectar a ollama: {exc}")
            self._connection_ok = False

        self._checked_at = now
        return self._connection_ok

    def generate_answer(
        self,
        query: str,
        context_chunks: list[tuple[float, "Chunk"]],
        language: str = "spanish",
    ) -> str:
        """Genera una respuesta fundamentada en los resultados."""
        logger.debug(f"Generando respuesta RAG para: {query}")

        context = self._build_context(context_chunks)
        prompt = self._build_prompt(query, context, language)

        try:
            result = self.client.generate(
                model=self.model,
                prompt=prompt,
                stream=False,
                options={"temperature": 0.3},
            )
            answer = getattr(result, "response", "")
            if not answer and isinstance(result, dict):
                answer = result.get("response", "")
            answer = answer.strip()

            if not answer:
                logger.warning("Respuesta vacia del LLM")
                return "No se pudo generar una respuesta adecuada."

            references = self._build_references(context_chunks)
            if references:
                return f"{answer}\n\nReferencias:\n{references}"
            return answer

        except ollama.ResponseError as exc:
            logger.error(f"Error de respuesta de ollama: {exc}")
            message = str(exc).lower()
            if "not found" in message or ("model" in message and "pull" in message):
                return (
                    f"El modelo '{self.model}' no esta disponible en Ollama.\n"
                    f"Ejecuta: ollama pull {self.model}"
                )
            return "Error al generar respuesta desde el modelo de Ollama."
        except ConnectionError:
            logger.error("No se puede conectar a ollama")
            return (
                "Error: no se puede conectar a Ollama. "
                f"Comprueba que este activo en {self.ollama_host}."
            )
        except Exception as exc:
            logger.error(f"Error inesperado en RAG: {exc}")
            return f"Error: {exc}"

    def _build_context(self, chunks: list[tuple[float, "Chunk"]]) -> str:
        """Construye el contexto a partir de los chunks."""
        context_parts: list[str] = []
        current_chars = 0

        for score, chunk in chunks:
            location = self._format_location(chunk)
            text = f"[{location}] {chunk.text}"
            chunk_size = len(text)

            if current_chars + chunk_size > self.max_context_chars:
                break

            context_parts.append(text)
            current_chars += chunk_size

        return "\n\n".join(context_parts)

    def _build_prompt(
        self,
        query: str,
        context: str,
        language: str = "spanish",
    ) -> str:
        """Construye el prompt para el modelo."""
        if language.lower() == "spanish":
            system_msg = (
                "Eres un asistente experto en el Quijote. "
                "Responde usando unicamente la informacion del contexto. "
                "Si no aparece, di 'No lo se'. Se conciso y preciso."
            )
            instruction = (
                "Usa el siguiente contexto del Quijote para responder.\n\n"
                f"CONTEXTO:\n{context}\n\n"
                f"PREGUNTA: {query}\n\n"
                "RESPUESTA:"
            )
        else:
            system_msg = (
                "You are an expert assistant for Don Quixote. "
                "Use only the provided context. If the answer is missing, say "
                "'I do not know'. Be concise."
            )
            instruction = (
                "Use the following context to answer.\n\n"
                f"CONTEXT:\n{context}\n\n"
                f"QUESTION: {query}\n\n"
                "ANSWER:"
            )

        return f"{system_msg}\n\n{instruction}"

    def _build_references(self, chunks: list[tuple[float, "Chunk"]]) -> str:
        """Genera referencias legibles a partir de los chunks usados."""
        references: list[str] = []
        seen: set[str] = set()

        for _, chunk in chunks:
            reference = f"- {self._format_location(chunk)} ({chunk.chapter_title})"
            if reference in seen:
                continue

            seen.add(reference)
            references.append(reference)
            if len(references) >= 5:
                break

        return "\n".join(references)

    @staticmethod
    def _format_location(chunk) -> str:
        """Formatea la localizacion legible de un chunk."""
        start = chunk.paragraph_num or "?"
        end = chunk.end_paragraph_num or start
        if start == end:
            paragraph_part = f"parrafo {start}"
        else:
            paragraph_part = f"parrafos {start}-{end}"
        return f"Capitulo {chunk.chapter}, {paragraph_part}"
