# Etiquetado NER
 
Las frases se separan con una linea en blanco.

Etiquetas admitidas:

- `O`
- `B-PER`, `I-PER`
- `B-LOC`, `I-LOC`
- `B-ORG`, `I-ORG`
- `B-MISC`, `I-MISC`

Antes de entrenar:

```bash
uv run fdi-pln-2610-p5 validate-ner --annotations annotations/ner/train.conll
```

