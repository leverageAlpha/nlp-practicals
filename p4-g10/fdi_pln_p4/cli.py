from __future__ import annotations

import typer

from .core.common import DEFAULT_LIMIT, SearchMethod

app = typer.Typer(
    help="CLI del buscador del Quijote.",
    invoke_without_command=True,
    add_completion=False,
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
        SearchMethod.EMBEDDINGS,
        "--method",
        "-m",
        help="Metodo de busqueda: embeddings medios de spaCy o TF-IDF.",
        case_sensitive=False,
    ),
) -> None:
    if ctx.invoked_subcommand is None:
        run_interactive(limit, method)


@app.command()
def search(
    query: str = typer.Argument(..., help="Consulta a buscar."),
    limit: int = typer.Option(
        DEFAULT_LIMIT, "--limit", "-l", help="Numero maximo de resultados."
    ),
    method: SearchMethod = typer.Option(
        SearchMethod.EMBEDDINGS,
        "--method",
        "-m",
        help="Metodo de busqueda: embeddings medios de spaCy o TF-IDF.",
        case_sensitive=False,
    ),
) -> None:
    from .core.search import run_search

    typer.echo(run_search(query, limit=max(1, limit), method=method))


if __name__ == "__main__":
    app()
