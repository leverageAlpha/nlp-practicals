# P5: Toves, Borogoves & Mome Raths

Practica 5 del equipo 10. El codigo queda consolidado en un paquete `p5`
ejecutable con `uv run fdi-pln-2610-p5`.

## Integrantes

- Daniel Coleto Quereda - dacoleto@ucm.es
- Alvaro Enol Alonso - alvaroea@ucm.es

## Estructura

```text
p5-g10/
|-- p5/                    # paquete importable
|   |-- attention.py        # atencion multi-cabezal
|   |-- transformer.py      # backbone transformer
|   |-- causal_llm.py       # cabeza causal para generacion
|   |-- causal_train.py     # bucle de pre-entrenamiento
|   |-- ner.py              # modelo NER y alineamiento BIO -> BPE
|   |-- ner_train.py        # bucle de fine-tuning NER
|   |-- tokenizer.py        # BPE minimo serializable
|   |-- corpus.py           # carga de corpus
|   |-- checkpoints.py      # guardado/carga de pesos
|   `-- cli.py              # comandos de entrega
|-- resources/              # corpus del profesor
|-- annotations/ner/        # etiquetas BIO en formato CoNLL/TSV
|-- weights/                # salida local de .pth
|-- reports/                # informe experimental
`-- pyproject.toml          # wheel y script fdi-pln-2610-p5
```

## Comandos

Desde esta carpeta:

```bash
uv run fdi-pln-2610-p5 --help
```

Pre-entrenar el LLM causal:

```bash
uv run fdi-pln-2610-p5 train-causal \
  --corpus resources \
  --output weights/p5_causal_2610.pth \
  --epochs 5 \
  --context-size 128
```

Generar texto:

```bash
uv run fdi-pln-2610-p5 generate \
  --weights weights/p5_causal_2610.pth \
  --prompt "alice and the cat "
```

Validar etiquetas NER antes de entrenar:

```bash
uv run fdi-pln-2610-p5 validate-ner --annotations annotations/ner/train.conll
```

Entrenar NER, inicializando el backbone desde el pre-entreno causal:

```bash
uv run fdi-pln-2610-p5 train-ner \
  --annotations annotations/ner/train.conll \
  --causal-weights weights/p5_causal_2610.pth \
  --output weights/p5_ner_2610.pth
```

Extraer entidades de un fichero:

```bash
uv run fdi-pln-2610-p5 entities texto.txt --weights weights/p5_ner_2610.pth
```

Construir el wheel:

```bash
uv build
```

El wheel resultante queda en `dist/fdi_pln_2610_p5-1.0-py3-none-any.whl`.

## Anotaciones NER

Las etiquetas se guardan en `annotations/ner/train.conll`, una palabra por linea:

```text
Alice B-PER
went O
to O
Wonderland B-LOC

```

El esquema disponible es BIO con `PER`, `LOC`, `ORG` y `MISC`. Las lineas en
blanco separan frases. Los ficheros `.conll` o `.tsv` dentro de
`annotations/ner/` se pueden entrenar juntos pasando la carpeta completa.
