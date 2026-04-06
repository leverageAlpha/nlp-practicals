# Practica 4 - Equipo 10

## Estado de esta parte

Este primer bloque deja la practica 4 organizada como subproyecto Python dentro del repositorio oficial.

## Estructura

```text
p4-g10/
├── fdi_pln_p4/
│   ├── core/
│   │   ├── __init__.py
│   │   └── search.py
│   ├── data/
│   │   └── quijote.htm
│   ├── __init__.py
│   ├── __main__.py
│   └── cli.py
├── MANIFEST.in
├── README.md
├── build-distribution.sh
├── p4.py
├── p4_cli.py
└── pyproject.toml
```

Notas:

- `fdi_pln_p4/` contiene el codigo ya preparado para empaquetarse.
- `p4.py` y `p4_cli.py` se mantienen como wrappers de compatibilidad mientras hacemos la migracion.
- `fdi_pln_p4/data/quijote.htm` guarda el corpus dentro del paquete.

## Ejecucion

```bash
uv run fdi-pln-26-10-p4 --help
```

## Construccion de la wheel

```bash
uv build --wheel
```

Wheel esperada:

- `dist/fdi_pln_26_10_p4-1.0-py3-none-any.whl`

## Dependencias

La descarga del modelo de spaCy se deja fuera del paquete. Se instala aparte cuando haga falta:

```bash
uv run python -m spacy download es_core_news_lg
```
