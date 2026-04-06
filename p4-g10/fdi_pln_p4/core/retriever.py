"""Modulo retriever: busqueda clasica y semantica."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from loguru import logger

from .embeddings import EmbeddingIndex, EmbeddingModel, cosine_similarity
from .indexing import TFIDFIndex
from .preprocessing import get_nlp, get_terms


class Retriever:
    """Sistema de retrieval: busqueda clasica y semantica."""

    def __init__(
        self,
        chunks: list,
        embedding_index: EmbeddingIndex | None = None,
        embedding_model: EmbeddingModel | None = None,
        embedding_cache_dir: Path | None = None,
    ) -> None:
        self.chunks = chunks
        self.tfidf_index = TFIDFIndex(chunks)
        self.embedding_index = embedding_index
        self.embedding_model = embedding_model
        self.embedding_cache_dir = embedding_cache_dir

    def _ensure_embedding_index(self) -> EmbeddingIndex:
        """Inicializa el indice semantico solo cuando hace falta."""
        if self.embedding_index is None:
            logger.info("Inicializando indice semantico bajo demanda...")
            self.embedding_index = EmbeddingIndex(
                self.chunks,
                embedding_model=self.embedding_model,
                cache_dir=self.embedding_cache_dir,
            )
        return self.embedding_index

    def _normalize_score(self, score: float, max_score: float) -> float:
        if max_score <= 0:
            return 0.0
        return max(0.0, score / max_score)

    def _term_jaccard(self, chunk_a, chunk_b) -> float:
        terms_a = set(chunk_a.terms)
        terms_b = set(chunk_b.terms)
        if not terms_a and not terms_b:
            return 0.0
        union = terms_a | terms_b
        if not union:
            return 0.0
        return len(terms_a & terms_b) / len(union)

    def _adjacency_bonus(self, chunk_a, chunk_b) -> float:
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
        """Diversifica resultados con MMR y filtro de casi duplicados."""
        if len(ranked) <= limit:
            return ranked

        max_score = max((score for score, _ in ranked), default=0.0)
        candidates = ranked[:]
        selected: list[tuple[float, "Chunk"]] = []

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

                if max_similarity >= near_duplicate_threshold:
                    continue

                mmr_value = (
                    relevance_weight * candidate_rel
                    - (1.0 - relevance_weight) * max_similarity
                )

                if mmr_value > best_value:
                    best_value = mmr_value
                    best_idx = idx

            if best_idx == -1:
                break

            selected.append(candidates.pop(best_idx))

        return selected

    def retrieve_classic(
        self, query: str, limit: int = 5
    ) -> list[tuple[float, "Chunk"]]:
        """Busqueda clasica por terminos y TF-IDF."""
        logger.debug(f"Busqueda clasica: {query}")

        query_terms = get_terms(get_nlp()(query))
        if not query_terms:
            logger.warning(f"No hay terminos en la query: {query}")
            return []

        query_weights = self.tfidf_index.get_chunk_weights(query_terms)

        results = []
        for chunk in self.chunks:
            if not chunk.weights:
                continue

            common_terms = set(query_weights.keys()) & set(chunk.weights.keys())
            if not common_terms:
                continue

            score = sum(
                query_weights[term] * chunk.weights[term] for term in common_terms
            )
            results.append((score, chunk))

        results.sort(
            key=lambda item: (
                -item[0],
                item[1].chapter,
                item[1].paragraph_num or 0,
            )
        )
        return self._diversify(results, limit=limit)

    def retrieve_semantic(
        self, query: str, limit: int = 5
    ) -> list[tuple[float, "Chunk"]]:
        """Busqueda semantica por similitud de embeddings."""
        logger.debug(f"Busqueda semantica: {query}")
        ranked = self._ensure_embedding_index().search_similar(
            query,
            limit=limit * 4,
            threshold=0.0,
        )
        return self._diversify(ranked, limit=limit)

    def retrieve_hybrid(
        self,
        query: str,
        limit: int = 5,
        weight_classic: float = 0.5,
        weight_semantic: float = 0.5,
    ) -> list[tuple[float, "Chunk"]]:
        """Busqueda hibrida: combina clasica y semantica."""
        logger.debug(f"Busqueda hibrida: {query}")

        classic_results = self.retrieve_classic(query, limit=limit * 4)
        semantic_results = self.retrieve_semantic(query, limit=limit * 4)

        combined_scores: dict[str, float] = {}

        if classic_results:
            max_classic = classic_results[0][0] if classic_results[0][0] > 0 else 1.0
            for score, chunk in classic_results:
                normalized = score / max_classic if max_classic > 0 else 0.0
                combined_scores[chunk.chunk_id] = weight_classic * normalized

        if semantic_results:
            max_semantic = semantic_results[0][0] if semantic_results[0][0] > 0 else 1.0
            for score, chunk in semantic_results:
                normalized = score / max_semantic if max_semantic > 0 else 0.0
                combined_scores[chunk.chunk_id] = (
                    combined_scores.get(chunk.chunk_id, 0.0)
                    + weight_semantic * normalized
                )

        results = [
            (combined_scores[chunk_id], self.tfidf_index.chunk_index[chunk_id])
            for chunk_id in combined_scores
        ]
        results.sort(
            key=lambda item: (
                -item[0],
                item[1].chapter,
                item[1].paragraph_num or 0,
            )
        )
        return self._diversify(results, limit=limit)
