# Buscador Inteligente del Quijote - Practica 4

**Version**: 1.0  
**Equipo**: 10  
**Integrantes**:
- Daniel Coleto Quereda - dacoleto@ucm.es
- Alvaro Enol Alonso - alvaroea@ucm.es

## Descripcion

Aplicacion de information retrieval sobre el Quijote con TUI interactiva en Textual y cuatro modos de trabajo:

1. **Busqueda clasica**: lematizacion, eliminacion de stopwords y ranking TF-IDF.
2. **Busqueda semantica**: recuperacion por embeddings agregados.
3. **Busqueda hibrida**: combinacion de ranking clasico y similitud semantica.
4. **RAG**: respuesta generada por LLM a partir del contexto recuperado.

## Requisitos cubiertos

- `README.md` en la raiz del proyecto.
- Ejecutable con `uv run fdi-pln-2610-p4`.
- Wheel esperado: `fdi_pln_2610_p4-1.0-py3-none-any.whl`.
- Corpus incluido en el paquete, pero no los modelos de IA.
- Preprocesado, indices y embeddings regenerables desde codigo.
- TUI interactiva con resultados puntuados y panel de actividad.

## Instalacion

```bash
cd p4-g10
uv sync
source .venv/bin/activate
```

## Ejecucion

```bash
uv run fdi-pln-2610-p4
```

Ese comando abre directamente la TUI.

## Uso de la TUI

- Escribe una consulta en el campo principal.
- Selecciona modo: `classic`, `semantic`, `hybrid` o `rag`.
- Ajusta el limite de resultados.
- Pulsa `Enter` o el boton `Buscar`.
- Selecciona una fila para ver el chunk completo en el panel derecho.
- El panel `ACTIVIDAD` muestra el estado de cada fase: carga, lematizacion, embeddings, recuperacion y generacion del modelo.


## Configuracion

La configuracion se realiza con variables de entorno. `.env` es opcional.

```bash
QUIJOTE_DATA_DIR=data
QUIJOTE_HTML_PATH=fdi_pln_p4/data/quijote.htm
QUIJOTE_CHUNK_SIZE=300
QUIJOTE_CHUNK_OVERLAP=50
QUIJOTE_RAG_ENABLED=true
QUIJOTE_RAG_MODEL=qwen3:4b
QUIJOTE_OLLAMA_HOST=http://localhost:11434
QUIJOTE_RAG_MAX_CONTEXT=4000
QUIJOTE_LOG_LEVEL=INFO
```

## Estructura

```text
fdi_pln_p4/
|-- fdi_pln_p4/
|   |-- core/
|   |   |-- preprocessing.py
|   |   |-- indexing.py
|   |   |-- embeddings.py
|   |   |-- retriever.py
|   |   `-- rag.py
|   |-- ui/
|   |   `-- tui.py
|   |-- config/
|   |   `-- __init__.py
|   |-- data/
|   |   `-- quijote.htm
|   |-- cli.py
|   `-- __main__.py
|-- tests/
|-- pyproject.toml
`-- README.md
```

## Build del wheel

```bash
uv build --wheel
```

Resultado esperado:

- `dist/fdi_pln_2610_p4-1.0-py3-none-any.whl`

## Notas

- El modelo spaCy en espanol se instala con `uv sync`.
- Si `ollama` no esta disponible, la aplicacion sigue funcionando sin RAG.
- El modelo RAG por defecto es `qwen3:4b`.
