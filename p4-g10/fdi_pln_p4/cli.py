from __future__ import annotations

import sys

import typer
from loguru import logger

from .config import settings
from .core.common import DEFAULT_LIMIT, SearchMethod

app = typer.Typer(
    help="CLI del buscador del Quijote (version 3/4).",
    invoke_without_command=True,
    add_completion=False,
)


def _configure_logging() -> None:
    logger.remove()
    logger.add(
        sys.stderr,
        level=settings.log_level,
        format=(
            "<level>{level: <8}</level> | <cyan>{name}</cyan>:"
            "<cyan>{function}</cyan> - <level>{message}</level>"
        ),
    )


def run_interactive(limit: int, method: SearchMethod) -> None:
    from .core.search import run_search

    typer.echo("Escribe una consulta. Pulsa Enter vacio para salir.")
    while True:
        query = typer.prompt("Consulta", default="", show_default=False).strip()
        if not query:
            typer.echo("Saliendo.")
            break
        typer.echo(run_search(query, limit=max(1, limit), method=method))
        typer.echo("")


@app.callback()
def main(
    ctx: typer.Context,
    limit: int = typer.Option(
        DEFAULT_LIMIT, "--limit", "-l", help="Numero maximo de resultados."
    ),
    method: SearchMethod = typer.Option(
        SearchMethod.TFIDF,
        "--method",
        "-m",
        help="Metodo de busqueda disponible en esta version.",
        case_sensitive=False,
    ),
) -> None:
    _configure_logging()
    if ctx.invoked_subcommand is None:
        run_interactive(limit, method)


@app.command()
def search(
    query: str = typer.Argument(..., help="Consulta a buscar."),
    limit: int = typer.Option(
        DEFAULT_LIMIT, "--limit", "-l", help="Numero maximo de resultados."
    ),
    method: SearchMethod = typer.Option(
        SearchMethod.TFIDF,
        "--method",
        "-m",
        help="Metodo de busqueda disponible en esta version.",
        case_sensitive=False,
    ),
) -> None:
    from .core.search import run_search

    _configure_logging()
    typer.echo(run_search(query, limit=max(1, limit), method=method))


if __name__ == "__main__":
    app()
