# Natural Language Processing Practicals

Personal and academic NLP portfolio repository built during the Natural Language Processing course at Universidad Complutense de Madrid.

The repository groups several practical assignments around language agents, speech reconstruction, custom text encoding, information retrieval, retrieval-augmented generation, and small transformer models. It is kept public as a record of hands-on learning and engineering progression.

## Collaborators

- Daniel Coleto Quereda
- Alvaro Enol Alonso

## Project Highlights

### Practice 1: Autonomous Negotiation Agent

Python agent that connects to a Butler-style environment, reads messages, reasons about inventory needs, and negotiates resource exchanges through an LLM-backed decision loop.

Key points:

- Ollama integration for decision generation.
- JSON Schema constraints to keep LLM output parseable.
- Mailbox state persistence to avoid duplicated actions.
- Runtime validation to prevent unsafe or impossible trades.

Read more: [Practice 1 README](./src/fdi_pln_2610_p1/README_P1.md)

### Practice 2: Speech Segment Reconstruction

Audio reconstruction exercise using Spanish, English, and French recordings. The goal was to synthesize target sentences from fragments of existing audio, reasoning at the phonetic level rather than only from spelling.

Key points:

- Manual phonetic segmentation.
- Cross-language sound approximation.
- Comparison between accents and pronunciation constraints.
- Original and synthesized audio samples.

Read more: [Practice 2 README](./p2-g10/README_P2.md)

### Practice 3: Custom Text Codec

Command-line utility for encoding and decoding between UTF-8 text and a custom course encoding named `PLNCG26`.

Key points:

- Byte-level text transformation.
- Accent, dieresis, uppercase, punctuation, and digit handling.
- Typer-based CLI.
- Binary sample files for validation.

Entry point: [`fdi-pln-2610-p3.py`](./fdi-pln-2610-p3.py)

### Practice 4: Quijote Search and RAG

Interactive information retrieval application over Don Quixote with classic, semantic, hybrid, and RAG search modes.

Key points:

- Text preprocessing with spaCy.
- TF-IDF style classic ranking.
- Embedding-based semantic retrieval.
- Hybrid ranking and LLM answer generation.
- Textual TUI for interactive exploration.

Read more: [Practice 4 README](./p4-g10/README.md)

### Practice 5: Tiny Transformer and NER

Small transformer project with causal language modeling and named entity recognition workflows.

Key points:

- Minimal BPE tokenizer.
- Multi-head attention and transformer backbone.
- Causal pretraining loop.
- BIO-aligned NER fine-tuning.
- CLI commands for training, generation, validation, and inference.

Read more: [Practice 5 README](./p5-g10/README.md)

## Tech Stack

- Python
- uv
- Typer
- spaCy
- Textual
- Ollama
- PyTorch
- NumPy
- Beautiful Soup

## Repository Structure

```text
.
|-- src/fdi_pln_2610_p1/   # Practice 1 autonomous negotiation agent
|-- p2-g10/                # Practice 2 audio reconstruction material
|-- fdi-pln-2610-p3.py     # Practice 3 custom text codec CLI
|-- p4-g10/                # Practice 4 information retrieval and RAG app
|-- p5-g10/                # Practice 5 tiny transformer and NER package
|-- binarios/              # Binary files used by the codec exercise
|-- pyproject.toml         # Main package configuration
`-- README.md
```

## How to Run

Install the main environment:

```bash
uv sync
```

Run Practice 1:

```bash
uv run fdi-pln-2610-p1
```

Run Practice 3:

```bash
uv run python fdi-pln-2610-p3.py --help
```

Each subproject includes its own setup and execution notes.

## Portfolio Note

This is a coursework repository, not a production NLP product. I keep it public because it shows practical work across multiple NLP areas: LLM agent design, audio reasoning, text encoding, search systems, RAG, and neural sequence modeling.
