"""Módulo retriever: búsqueda clásica y semántica.

Integra búsqueda por TF-IDF y por embeddings.
"""

from __future__ import annotations

from pathlib import Path

from loguru import logger
import numpy as np

from .preprocessing import get_terms, get_nlp
from .indexing import TFIDFIndex
from .embeddings import EmbeddingIndex, EmbeddingModel, cosine_similarity


class Retriever:
    """Sistema de retrieval: búsqueda clásica y semántica."""

    def __init__(
        self,
        chunks: list,
        embedding_index: EmbeddingIndex | None = None,
        embedding_model: EmbeddingModel | None = None,
        embedding_cache_dir: Path | None = None,
    ) -> None:
        """Inicializa el retriever.

        Args:
            chunks: lista de chunks indexados
            embedding_index: índice de embeddings (si ya está construido)
            embedding_model: modelo de embeddings para inicialización perezosa
            embedding_cache_dir: directorio de caché para embeddings
        """
        self.chunks = chunks
        self.tfidf_index = TFIDFIndex(chunks)
        self.embedding_index = embedding_index
        self.embedding_model = embedding_model
        self.embedding_cache_dir = embedding_cache_dir

    def _ensure_embedding_index(self) -> EmbeddingIndex:
        """Inicializa embeddings solo cuando son necesarios."""
        if self.embedding_index is None:
            logger.info("Inicializando índice semántico bajo demanda...")
            self.embedding_index = EmbeddingIndex(
                self.chunks,
                embedding_model=self.embedding_model,
                cache_dir=self.embedding_cache_dir,
            )
        return self.embedding_index

    def warmup_semantic_index(self) -> bool:
        """Precalienta el índice semántico para búsquedas fluidas."""
        try:
            self._ensure_embedding_index()
            return True
        except Exception as exc:
            logger.warning(f"No se pudo precalentar índice semántico: {exc}")
            return False

    @staticmethod
    def _normalize_score(score: float, max_score: float) -> float:
        if max_score <= 0:
            return 0.0
        return max(0.0, score / max_score)

    @staticmethod
    def _term_jaccard(chunk_a, chunk_b) -> float:
        terms_a = set(chunk_a.terms)
        terms_b = set(chunk_b.terms)
        if not terms_a and not terms_b:
            return 0.0
        union = terms_a | terms_b
        if not union:
            return 0.0
        return len(terms_a & terms_b) / len(union)

    @staticmethod
    def _adjacency_bonus(chunk_a, chunk_b) -> float:
        if (
            chunk_a.chapter == chunk_b.chapter
            and chunk_a.paragraph_num is not None
            and chunk_b.paragraph_num is not None
            and abs(chunk_a.paragraph_num - chunk_b.paragraph_num) <= 1
        ):
            return 0.15
        return 0.0

    def _chunk_similarity(self, chunk_a, chunk_b) -> float:
        similarity = self._term_jaccard(chunk_a, chunk_b)
        if chunk_a.embedding and chunk_b.embedding:
            emb_a = np.array(chunk_a.embedding)
            emb_b = np.array(chunk_b.embedding)
            similarity = max(similarity, max(0.0, cosine_similarity(emb_a, emb_b)))

        similarity += self._adjacency_bonus(chunk_a, chunk_b)
        return min(1.0, similarity)

    def _diversify(
        self,
        ranked: list[tuple[float, "Chunk"]],
        limit: int,
        relevance_weight: float = 0.75,
        near_duplicate_threshold: float = 0.9,
    ) -> list[tuple[float, "Chunk"]]:
        """Diversifica resultados con MMR + filtro de casi duplicados."""
        if len(ranked) <= limit:
            return ranked

        max_score = max((score for score, _ in ranked), default=0.0)
        candidates = ranked[:]
        selected: list[tuple[float, "Chunk"]] = []

        # Primera selección: el más relevante.
        first = candidates.pop(0)
        selected.append(first)

        while candidates and len(selected) < limit:
            best_idx = -1
            best_value = float("-inf")

            for idx, (raw_score, candidate_chunk) in enumerate(candidates):
                candidate_rel = self._normalize_score(raw_score, max_score)
                max_similarity = max(
                    self._chunk_similarity(candidate_chunk, chosen_chunk)
                    for _, chosen_chunk in selected
                )

                # Filtro duro para eliminar casi duplicados.
                if max_similarity >= near_duplicate_threshold:
                    continue

                mmr_value = (
                    relevance_weight * candidate_rel - (1.0 - relevance_weight) * max_similarity
                )

                if mmr_value > best_value:
                    best_value = mmr_value
                    best_idx = idx

            if best_idx == -1:
                break

            selected.append(candidates.pop(best_idx))

        return selected

    def retrieve_classic(self, query: str, limit: int = 5) -> list[tuple[float, "Chunk"]]:
        """Búsqueda clásica por términos y TF-IDF.

        Args:
            query: texto de búsqueda
            limit: número máximo de resultados

        Returns:
            lista de (score, chunk)
        """
        logger.debug(f"Búsqueda clásica: {query}")

        # Procesar query igual que chunks
        query_terms = get_terms(get_nlp()(query))

        if not query_terms:
            logger.warning(f"No hay términos en la query: {query}")
            return []

        # Calcular pesos TF-IDF de la query
        query_weights = self.tfidf_index.get_chunk_weights(query_terms)

        # Buscar en chunks
        results = []
        for chunk in self.chunks:
            if not chunk.weights:
                continue

            # Términos comunes entre query y chunk
            common_terms = set(query_weights.keys()) & set(chunk.weights.keys())
            if not common_terms:
                continue

            # Score: suma de productos de pesos comunes
            score = sum(query_weights[term] * chunk.weights[term] for term in common_terms)
            results.append((score, chunk))

        # Ordenar por score descendente
        results.sort(
            key=lambda x: (
                -x[0],
                x[1].chapter,
                x[1].paragraph_num or 0,
            )
        )

        diversified = self._diversify(results, limit=limit)
        logger.debug(
            f"Búsqueda clásica: {len(results)} resultados, {len(diversified)} tras diversificación"
        )
        return diversified

    def retrieve_semantic(self, query: str, limit: int = 5) -> list[tuple[float, "Chunk"]]:
        """Búsqueda semántica por similitud de embeddings.

        Args:
            query: texto de búsqueda
            limit: número máximo de resultados

        Returns:
            lista de (similitud, chunk)
        """
        logger.debug(f"Búsqueda semántica: {query}")
        ranked = self._ensure_embedding_index().search_similar(
            query,
            limit=limit * 4,
            threshold=0.0,
        )
        diversified = self._diversify(ranked, limit=limit)
        logger.debug(
            f"Búsqueda semántica: {len(ranked)} resultados, {len(diversified)} tras diversificación"
        )
        return diversified

    def retrieve_hybrid(
        self,
        query: str,
        limit: int = 5,
        weight_classic: float = 0.5,
        weight_semantic: float = 0.5,
    ) -> list[tuple[float, "Chunk"]]:
        """Búsqueda híbrida: combina clásica y semántica.

        Args:
            query: texto de búsqueda
            limit: número máximo de resultados
            weight_classic: peso para búsqueda clásica (0-1)
            weight_semantic: peso para búsqueda semántica (0-1)

        Returns:
            lista de (score_combinado, chunk)
        """
        logger.debug(f"Búsqueda híbrida: {query}")

        classic_results = self.retrieve_classic(query, limit=limit * 4)
        semantic_results = self.retrieve_semantic(query, limit=limit * 4)

        # Normalizar scores (0-1)
        combined_scores: dict[str, float] = {}

        # Agregar resultados clásicos
        if classic_results:
            max_classic = classic_results[0][0] if classic_results[0][0] > 0 else 1.0
            for score, chunk in classic_results:
                normalized = score / max_classic if max_classic > 0 else 0
                combined_scores[chunk.chunk_id] = weight_classic * normalized

        # Agregar resultados semánticos
        if semantic_results:
            max_semantic = semantic_results[0][0] if semantic_results[0][0] > 0 else 1.0
            for score, chunk in semantic_results:
                normalized = score / max_semantic if max_semantic > 0 else 0
                combined_scores[chunk.chunk_id] = (
                    combined_scores.get(chunk.chunk_id, 0) + weight_semantic * normalized
                )

        # Crear resultado final
        results = [
            (
                combined_scores[chunk_id],
                self.tfidf_index.chunk_index[chunk_id],
            )
            for chunk_id in combined_scores
        ]

        results.sort(
            key=lambda x: (
                -x[0],
                x[1].chapter,
                x[1].paragraph_num or 0,
            )
        )
        diversified = self._diversify(results, limit=limit)
        logger.debug(
            f"Búsqueda híbrida: {len(results)} resultados combinados, "
            f"{len(diversified)} tras diversificación"
        )
        return diversified
