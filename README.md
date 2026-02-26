# PLN Practica 1 - Equipo 10

## Integrantes

- Daniel Coleto Quereda - dacoleto@ucm.es
- Alvaro Enol Alonso - alvaroea@ucm.es

## Descripcion

Agente comerciante autonomo para Butler.
La estrategia activa en `src` es **agente.py** (alias por defecto `NOMBRE=groot`).

## Requisitos

- Python 3.12+
- `uv`
- Ollama activo (`ollama serve`)
- Modelo disponible (`ollama pull qwen3:8b`)

## Configuracion

Variable obligatoria:

```bash
export FDI_PLN__BUTLER_ADDRESS="http://147.96.84.134:7719"
```

Tambien puede usarse `.env`:

```env
FDI_PLN__BUTLER_ADDRESS="http://147.96.84.134:7719"
NOMBRE="groot"
MODELO="qwen3:8b"
MODO_MONOPUESTO=false
```

Estado local de correos leidos:
- Por defecto se guarda en `~/.fdi_pln_2610_p1/correos_leidos.json`.
- Se puede cambiar con `FDI_PLN_STATE_DIR`.

## Ejecucion

```bash
uv run fdi-pln-2610-p1
```

## Validacion de formato

```bash
uv format --check
```

## Build de wheel

```bash
uv build
```

Genera un wheel con nombre tipo:
`fdi_pln_2610_p1-1.0-py3-none-any.whl`
