"""Módulo core."""

from .preprocessing import Chunk, load_and_process, get_nlp
from .indexing import TFIDFIndex
from .embeddings import EmbeddingIndex, EmbeddingModel
from .retriever import Retriever
from .rag import RAGEngine

__all__ = [
    "Chunk",
    "load_and_process",
    "get_nlp",
    "TFIDFIndex",
    "EmbeddingIndex",
    "EmbeddingModel",
    "Retriever",
    "RAGEngine",
]
