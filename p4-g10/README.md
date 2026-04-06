# Practica 4 - Equipo 10

## Estado de esta parte

Esta version 3/4 deja preparada la practica con:

- empaquetado y wheel
- preprocesado en chunks con overlap
- busqueda clasica por lemas y TF-IDF
- busqueda semantica con embeddings de spaCy
- busqueda hibrida combinando ambos metodos

La interfaz sigue siendo una CLI sencilla para mantener esta entrega intermedia clara y facil de subir.

## Estructura

```text
p4-g10/
|-- fdi_pln_p4/
|   |-- config/
|   |   `-- __init__.py
|   |-- core/
|   |   |-- __init__.py
|   |   |-- common.py
|   |   |-- embeddings.py
|   |   |-- indexing.py
|   |   |-- preprocessing.py
|   |   |-- retriever.py
|   |   `-- search.py
|   |-- data/
|   |   `-- quijote.htm
|   |-- __init__.py
|   |-- __main__.py
|   `-- cli.py
|-- MANIFEST.in
|-- README.md
|-- build-distribution.sh
|-- p4.py
|-- p4_cli.py
`-- pyproject.toml
```

## Ejecucion

```bash
uv run fdi-pln-26-10-p4
```

Tambien se puede usar en modo directo:

```bash
uv run fdi-pln-26-10-p4 search "molinos de viento" --method hybrid
```

## Construccion de la wheel

```bash
uv build --wheel
```

Wheel esperada:

- `dist/fdi_pln_26_10_p4-1.0-py3-none-any.whl`

## Requisitos previos

Hace falta instalar un modelo de spaCy en espanol. Para la parte semantica se necesita uno con vectores:

```bash
uv run python -m spacy download es_core_news_lg
```

Si solo se quiere usar la busqueda clasica, tambien sirve:

```bash
uv run python -m spacy download es_core_news_sm
```
