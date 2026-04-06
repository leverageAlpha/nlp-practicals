# Buscador Inteligente del Quijote - Práctica 4

**Versión**: 1.0  
**Equipo**: 10  
**Integrantes**:
- Daniel Coleto Quereda - dacoleto@ucm.es
- Alvaro Enol Alonso - alvaroea@ucm.es

## Descripción

Aplicación de **information retrieval** sobre el Quijote en modo **TUI interactivo** (Textual), con tres estrategias:

1. **Búsqueda clásica**: lematización + stopwords + ranking TF-IDF.
2. **Búsqueda semántica**: similitud por embeddings.
3. **RAG (opcional)**: respuesta generada por LLM usando contexto recuperado.

## Requisitos técnicos cubiertos

- `README.md` en la raíz.
- Ejecutable con `uv run fdi-pln-26-10-p4`.
- Formato compatible con `uv format --check`.
- Funciona en Linux.
- Incluye datos del corpus (`quijote.htm`), pero no modelos de IA.
- Preprocesado e índices regenerables desde código.
- Wheel de entrega con formato: `fdi_pln_26_10_p4-1.0-py3-none-any.whl`.

## Instalación

```bash
uv sync
```

No hace falta descargar recursos NLP manualmente.

## Ejecución

```bash
uv run fdi-pln-26-10-p4
```

Ese comando abre directamente la TUI.
Tambien se incluye un alias compatible: `uv run fid-pln-26-10-p4`.

## Uso de la TUI

- Escribe consulta en el campo principal.
- Selecciona modo: `classic`, `semantic`, `hybrid`, `rag`.
- Ajusta límite de resultados.
- Pulsa `Enter` o botón `Buscar`.
- Selecciona una fila para ver detalle completo en el panel derecho.
- Los embeddings se precalientan al arrancar para evitar esperas durante la sesión.

Atajos:

- `F5`: buscar
- `Ctrl+L`: limpiar
- `Ctrl+K`: foco en consulta
- `q` o `Ctrl+C`: salir

## Configuración simple

La configuración se hace con variables de entorno (`.env` opcional en raíz):

```bash
QUIJOTE_DATA_DIR=data
QUIJOTE_HTML_PATH=fdi_pln_p4/data/quijote.htm
QUIJOTE_CHUNK_SIZE=300
QUIJOTE_CHUNK_OVERLAP=50
QUIJOTE_RAG_ENABLED=true
QUIJOTE_RAG_MODEL=llama3
QUIJOTE_OLLAMA_HOST=http://localhost:11434
QUIJOTE_RAG_MAX_CONTEXT=4000
QUIJOTE_LOG_LEVEL=INFO
```

## Estructura

```text
fdi_pln_p4/
├── fdi_pln_p4/
│   ├── core/
│   │   ├── preprocessing.py
│   │   ├── indexing.py
│   │   ├── embeddings.py
│   │   ├── retriever.py
│   │   └── rag.py
│   ├── ui/
│   │   └── tui.py
│   ├── config/
│   │   └── __init__.py
│   ├── data/
│   │   └── quijote.htm
│   ├── cli.py
│   └── __main__.py
├── pyproject.toml
└── README.md
```

## Build de wheel

```bash
uv build --wheel
```

Resultado esperado:

- `dist/fdi_pln_26_10_p4-1.0-py3-none-any.whl`

## Notas

- El modelo spaCy en español (`es_core_news_lg`) se instala automáticamente con `uv sync`.
- Si `ollama` no está disponible, la aplicación sigue funcionando sin RAG.
