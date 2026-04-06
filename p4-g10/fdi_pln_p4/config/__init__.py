"""Configuración simple de la aplicación.

Sin capas dinámicas ni entornos complejos: solo variables de entorno
(con soporte de `.env`) y defaults claros.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PACKAGE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = PACKAGE_DIR.parent

# Carga opcional de variables desde `.env` en la raíz del proyecto.
load_dotenv(PROJECT_ROOT / ".env")


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(slots=True)
class Settings:
    """Ajustes de ejecución del buscador."""

    data_dir: Path
    html_path: Path
    chunk_size: int
    chunk_overlap: int
    rag_enabled: bool
    rag_model: str
    ollama_host: str
    rag_max_context: int
    log_level: str

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            data_dir=Path(os.getenv("QUIJOTE_DATA_DIR", str(PROJECT_ROOT / "data"))),
            html_path=Path(
                os.getenv(
                    "QUIJOTE_HTML_PATH",
                    str(PACKAGE_DIR / "data" / "quijote.htm"),
                )
            ),
            chunk_size=max(50, _env_int("QUIJOTE_CHUNK_SIZE", 300)),
            chunk_overlap=max(0, _env_int("QUIJOTE_CHUNK_OVERLAP", 50)),
            rag_enabled=_env_bool("QUIJOTE_RAG_ENABLED", True),
            rag_model=os.getenv("QUIJOTE_RAG_MODEL", "llama3"),
            ollama_host=os.getenv("QUIJOTE_OLLAMA_HOST", "http://localhost:11434"),
            rag_max_context=max(500, _env_int("QUIJOTE_RAG_MAX_CONTEXT", 4000)),
            log_level=os.getenv("QUIJOTE_LOG_LEVEL", "INFO").upper(),
        )

    def resolve_html_path(self) -> Path:
        """Resuelve la ruta del corpus, con fallback seguro al paquete."""
        configured = self.html_path.expanduser()
        if configured.exists() and configured.is_file():
            return configured

        packaged = PACKAGE_DIR / "data" / "quijote.htm"
        if packaged.exists() and packaged.is_file():
            return packaged

        return configured


settings = Settings.from_env()
settings.data_dir.mkdir(parents=True, exist_ok=True)

__all__ = ["settings", "Settings"]
