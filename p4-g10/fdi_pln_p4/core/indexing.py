"""Módulo de indexing con TF-IDF.

Construye índices y computa pesos TF-IDF para búsqueda clásica.
"""

from __future__ import annotations

from collections import Counter
from math import log

from loguru import logger


class TFIDFIndex:
    """Índice TF-IDF para búsqueda clásica por términos."""

    def __init__(self, chunks: list) -> None:
        """Construye el índice TF-IDF.

        Args:
            chunks: lista de chunks preprocesados
        """
        self.chunks = chunks
        self.idf: dict[str, float] = {}
        self.chunk_index: dict[str, "Chunk"] = {}

        self._build_index()

    def _build_index(self) -> None:
        """Construye el índice: IDF y pesos TF-IDF por chunk."""
        logger.debug("Construyendo índice TF-IDF...")

        # Calcular IDF: Document Frequency
        df = Counter()
        for chunk in self.chunks:
            df.update(set(chunk.terms))  # Conjunto para contar por chunk

        total_docs = len(self.chunks) or 1
        self.idf = {
            term: log((1 + total_docs) / (1 + freq)) + 1 for term, freq in df.items()
        }

        # Calcular TF-IDF para cada chunk
        for chunk in self.chunks:
            if not chunk.terms:
                continue

            # TF: frecuencia de término en el chunk
            tf = Counter(chunk.terms)
            total_terms = sum(tf.values()) or 1

            # TF-IDF = (TF) * (IDF)
            weights = {
                term: (freq / total_terms) * self.idf[term] for term, freq in tf.items()
            }

            chunk.weights = weights
            self.chunk_index[chunk.chunk_id] = chunk

        logger.debug(f"Índice TF-IDF construido: {len(self.idf)} términos únicos")

    def get_idf(self, term: str) -> float:
        """Obtiene IDF de un término."""
        return self.idf.get(term, 0.0)

    def get_chunk_weights(self, terms: list[str]) -> dict[str, float]:
        """Calcula pesos TF-IDF para un conjunto de términos.

        Args:
            terms: lista de términos (ya lematizados y normalizados)

        Returns:
            dict term -> weight
        """
        tf = Counter(terms)
        total_terms = sum(tf.values()) or 1

        weights = {
            term: (freq / total_terms) * self.idf.get(term, 0)
            for term, freq in tf.items()
        }
        return weights
