"""Modulo de embeddings para busqueda semantica.

Genera embeddings de chunks y consultas usando spaCy,
con agregacion por suma y busqueda por similitud coseno.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import spacy
from loguru import logger

if TYPE_CHECKING:
    from .preprocessing import Chunk


CACHE_VERSION = 2


def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """Calcula similitud coseno entre dos vectores."""
    if vec1.size == 0 or vec2.size == 0:
        return 0.0

    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)

    if norm1 == 0 or norm2 == 0:
        return 0.0

    return float(np.dot(vec1, vec2) / (norm1 * norm2))


class EmbeddingModel:
    """Generador y gestor de embeddings usando spaCy."""

    def __init__(self) -> None:
        self.model = self._load_model()
        self.vector_size = self.model.vocab.vectors_length

    @staticmethod
    def _load_model() -> spacy.Language:
        """Carga un modelo spaCy con vectores."""
        disable = ["parser", "ner", "tagger", "lemmatizer", "morphologizer"]
        for model_name in ("es_core_news_lg", "es_core_news_md"):
            try:
                logger.debug(f"Cargando modelo spaCy con embeddings: {model_name}")
                return spacy.load(model_name, disable=disable)
            except OSError:
                continue

        raise RuntimeError(
            "No hay modelo spaCy con vectores disponible "
            "(necesario para busqueda semantica). "
            "Instala `es_core_news_lg` o `es_core_news_md`."
        )

    def get_embedding(self, text: str) -> np.ndarray:
        """Obtiene el embedding agregado para un texto."""
        doc = self.model(text)

        vectors = []
        for token in doc:
            if not token.is_stop and not token.is_punct and token.has_vector:
                vectors.append(token.vector)

        if not vectors:
            return np.zeros(self.vector_size)

        return np.sum(vectors, axis=0)

    def get_query_embedding(self, query: str) -> np.ndarray:
        """Obtiene el embedding para una consulta."""
        return self.get_embedding(query)


class EmbeddingIndex:
    """Indice de embeddings para busqueda semantica."""

    def __init__(
        self,
        chunks: list,
        embedding_model: EmbeddingModel | None = None,
        cache_dir: Path | None = None,
    ) -> None:
        self.chunks = chunks
        self.model = embedding_model or EmbeddingModel()
        self.cache_dir = cache_dir
        self.embeddings: dict[str, np.ndarray] = {}

        self._load_or_build_embeddings()

    def _load_or_build_embeddings(self) -> None:
        """Carga embeddings del cache o los construye."""
        logger.info("Construyendo embeddings para chunks...")

        if self.cache_dir:
            cache_file = self.cache_dir / "embeddings_cache.json"
            cache_signature = self._get_cache_signature()
            if cache_file.exists() and self._load_from_cache(
                cache_file, cache_signature
            ):
                return

        self._build_embeddings()

    def _build_embeddings(self) -> None:
        """Construye embeddings para todos los chunks."""
        self.embeddings.clear()
        for index, chunk in enumerate(self.chunks):
            if index % 100 == 0:
                logger.debug(f"Procesando embedding {index}/{len(self.chunks)}")

            embedding = self.model.get_embedding(chunk.text)
            self.embeddings[chunk.chunk_id] = embedding
            chunk.embedding = embedding.tolist()

        if self.cache_dir:
            cache_file = self.cache_dir / "embeddings_cache.json"
            self._save_to_cache(cache_file)

        logger.info(f"Embeddings construidos: {len(self.embeddings)} chunks")

    def _get_cache_signature(self) -> str:
        """Calcula una firma del estado actual de los chunks."""
        digest = hashlib.sha256()
        digest.update(str(CACHE_VERSION).encode("utf-8"))
        digest.update(str(self.model.vector_size).encode("utf-8"))
        digest.update(self.model.model.meta.get("name", "spacy").encode("utf-8"))

        for chunk in self.chunks:
            digest.update(chunk.chunk_id.encode("utf-8"))
            digest.update(b"\0")
            digest.update(chunk.text.encode("utf-8", errors="ignore"))
            digest.update(b"\0")

        return digest.hexdigest()

    def _load_from_cache(self, cache_file: Path, expected_signature: str) -> bool:
        """Carga embeddings desde cache."""
        logger.debug(f"Cargando embeddings desde {cache_file}")
        try:
            with cache_file.open() as file:
                payload = json.load(file)

            if not isinstance(payload, dict) or "embeddings" not in payload:
                logger.info(
                    "Cache de embeddings antiguo o incompatible. Regenerando..."
                )
                return False

            if payload.get("signature") != expected_signature:
                logger.info("Cache de embeddings desactualizado. Regenerando...")
                return False

            data = payload.get("embeddings", {})
            self.embeddings.clear()

            missing_chunks = []
            for chunk in self.chunks:
                if chunk.chunk_id not in data:
                    missing_chunks.append(chunk)
                    continue

                emb = np.array(data[chunk.chunk_id], dtype=float)
                if emb.size != self.model.vector_size:
                    missing_chunks.append(chunk)
                    continue

                self.embeddings[chunk.chunk_id] = emb
                chunk.embedding = emb.tolist()

            if missing_chunks:
                logger.info(
                    "Embeddings faltantes o incompatibles: "
                    f"{len(missing_chunks)}/{len(self.chunks)}. Regenerando..."
                )
                for index, chunk in enumerate(missing_chunks):
                    if index % 100 == 0:
                        logger.debug(
                            f"Regenerando embedding {index}/{len(missing_chunks)}"
                        )
                    emb = self.model.get_embedding(chunk.text)
                    self.embeddings[chunk.chunk_id] = emb
                    chunk.embedding = emb.tolist()

                self._save_to_cache(cache_file)

            logger.debug(f"Cargados {len(self.embeddings)} embeddings")
            return True
        except Exception as exc:
            logger.warning(f"Error cargando cache: {exc}. Reconstruyendo...")
            return False

    def _save_to_cache(self, cache_file: Path) -> None:
        """Guarda embeddings en cache JSON."""
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            data = {
                "version": CACHE_VERSION,
                "signature": self._get_cache_signature(),
                "vector_size": self.model.vector_size,
                "embeddings": {
                    chunk_id: embedding.tolist()
                    for chunk_id, embedding in self.embeddings.items()
                },
            }
            with cache_file.open("w") as file:
                json.dump(data, file)
            logger.debug(f"Cache de embeddings guardado en {cache_file}")
        except Exception as exc:
            logger.warning(f"No se pudo guardar cache: {exc}")

    def search_similar(
        self,
        query: str,
        limit: int = 5,
        threshold: float = 0.0,
    ) -> list[tuple[float, "Chunk"]]:
        """Busca chunks similares por embedding."""
        query_embedding = self.model.get_query_embedding(query)

        similarities: list[tuple[float, Chunk]] = []
        for chunk in self.chunks:
            if not chunk.embedding:
                continue

            chunk_embedding = np.array(chunk.embedding)
            similarity = cosine_similarity(query_embedding, chunk_embedding)
            if similarity >= threshold:
                similarities.append((similarity, chunk))

        similarities.sort(key=lambda item: -item[0])
        return similarities[:limit]
