"""Command line interface for P5."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import torch
import typer
from loguru import logger
from rich.console import Console

from p5.causal_llm import CausalLLM
from p5.causal_train import train as train_causal_loop
from p5.checkpoints import save_checkpoint, torch_load
from p5.corpus import load_corpus
from p5.ner import LABEL2ID, NERLLM, NUM_LABELS, load_ner_data, predict_entities_in_text
from p5.ner import validate_bio as validate_bio_sequences
from p5.ner_train import train as train_ner_loop
from p5.tokenizer import BPETokenizer

PROJECT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS = PROJECT_DIR / "resources"
DEFAULT_ANNOTATIONS = PROJECT_DIR / "annotations" / "ner" / "train.conll"
DEFAULT_CAUSAL_WEIGHTS = PROJECT_DIR / "weights" / "p5_causal_2610.pth"
DEFAULT_NER_WEIGHTS = PROJECT_DIR / "weights" / "p5_ner_2610.pth"

app = typer.Typer(
    no_args_is_help=True,
    help="Tiny transformer for P5: pre-train, generate, fine-tune NER and extract entities.",
)
console = Console()


def configure_logging() -> None:
    logger.remove()
    logger.add(sys.stderr, level="INFO", format="<level>{message}</level>")


def resolve_device(device: str) -> str:
    if device == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cuda" and not torch.cuda.is_available():
        raise typer.BadParameter("CUDA was requested, but torch cannot see a CUDA device")
    return device


def _history_metrics(history: list[dict[str, float]]) -> dict[str, object]:
    return {"history": history, "final": history[-1] if history else {}}


def _load_causal_model(
    weights: Path,
    device: str,
) -> tuple[dict[str, object], BPETokenizer, CausalLLM]:
    checkpoint = torch_load(weights, device)
    tokenizer = BPETokenizer.from_state(checkpoint["tokenizer_state"])
    model = CausalLLM(**checkpoint["model_config"])
    model.load_state_dict(checkpoint["model_state_dict"])
    model.to(device)
    model.eval()
    return checkpoint, tokenizer, model


def _load_ner_model(weights: Path, device: str) -> tuple[dict[str, object], BPETokenizer, NERLLM]:
    checkpoint = torch_load(weights, device)
    tokenizer = BPETokenizer.from_state(checkpoint["tokenizer_state"])
    config = dict(checkpoint["model_config"])
    num_labels = int(config.pop("num_labels", NUM_LABELS))
    model = NERLLM(**config, num_labels=num_labels)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.to(device)
    model.eval()
    return checkpoint, tokenizer, model


@app.command("train-causal")
def train_causal(
    corpus: Path = typer.Option(
        DEFAULT_CORPUS, "--corpus", "-c", help="File or folder with .txt files."
    ),
    output: Path = typer.Option(DEFAULT_CAUSAL_WEIGHTS, "--output", "-o", help="Output .pth path."),
    vocab_size: int = typer.Option(300, help="BPE vocabulary size."),
    context_size: int = typer.Option(128, help="Transformer context length."),
    d_model: int = typer.Option(128, help="Embedding/hidden dimension."),
    n_heads: int = typer.Option(4, help="Number of attention heads."),
    n_layers: int = typer.Option(4, help="Number of transformer blocks."),
    expansion: int = typer.Option(4, help="Feed-forward expansion factor."),
    dropout: float = typer.Option(0.1, help="Dropout rate."),
    epochs: int = typer.Option(5, help="Training epochs."),
    batch_size: int = typer.Option(64, help="Batch size."),
    lr: float = typer.Option(3e-4, help="Learning rate."),
    train_ratio: float = typer.Option(0.9, help="Train split ratio."),
    device: str = typer.Option("auto", help="auto, cpu or cuda."),
    seed: int | None = typer.Option(None, help="Optional torch seed."),
) -> None:
    """Pre-train the causal language model and save a checkpoint."""
    configure_logging()
    if seed is not None:
        torch.manual_seed(seed)

    resolved_device = resolve_device(device)
    text = load_corpus(corpus)
    console.print(f"Corpus: {len(text):,} characters from {corpus}")
    tokenizer = BPETokenizer(text, vocab_size=vocab_size)
    tokens = tokenizer.encode(text)
    console.print(f"Tokenizer: {tokenizer.vocab_size:,} tokens | corpus: {len(tokens):,} ids")

    model_config = {
        "vocab_size": tokenizer.vocab_size,
        "max_seq_len": context_size,
        "d_model": d_model,
        "n_heads": n_heads,
        "n_layers": n_layers,
        "expansion": expansion,
        "dropout": dropout,
    }
    model = CausalLLM(**model_config).to(resolved_device)
    console.print(f"Training causal LM on {resolved_device}")
    history = train_causal_loop(
        model,
        tokens,
        epochs=epochs,
        context_size=context_size,
        batch_size=batch_size,
        lr=lr,
        train_ratio=train_ratio,
    )

    save_checkpoint(
        output,
        task="causal",
        model=model,
        tokenizer=tokenizer,
        model_config=model_config,
        train_config={
            "corpus": str(corpus),
            "vocab_size": vocab_size,
            "context_size": context_size,
            "epochs": epochs,
            "batch_size": batch_size,
            "lr": lr,
            "train_ratio": train_ratio,
            "seed": seed,
        },
        metrics=_history_metrics(history),
    )
    console.print(f"Saved causal checkpoint: {output}")


@app.command()
def generate(
    weights: Path = typer.Option(
        DEFAULT_CAUSAL_WEIGHTS, "--weights", "-w", help="Causal .pth file."
    ),
    prompt: str = typer.Option("alice ", "--prompt", "-p", help="Prompt to continue."),
    max_tokens: int = typer.Option(120, "--max-tokens", "-n", help="Number of tokens to generate."),
    temperature: float = typer.Option(0.8, help="Sampling temperature."),
    top_k: int | None = typer.Option(None, help="Optional top-k sampling."),
    device: str = typer.Option("auto", help="auto, cpu or cuda."),
) -> None:
    """Generate text from a trained causal checkpoint."""
    configure_logging()
    resolved_device = resolve_device(device)
    _, tokenizer, model = _load_causal_model(weights, resolved_device)
    prompt_ids = tokenizer.encode(prompt)
    generated = model.generate(
        prompt_ids,
        max_tokens=max_tokens,
        temperature=temperature,
        top_k=top_k,
    )
    console.print(prompt + tokenizer.decode(generated))


@app.command("train-ner")
def train_ner(
    annotations: Path = typer.Option(
        DEFAULT_ANNOTATIONS,
        "--annotations",
        "-a",
        help="CoNLL/TSV annotations file or folder.",
    ),
    output: Path = typer.Option(DEFAULT_NER_WEIGHTS, "--output", "-o", help="Output .pth path."),
    causal_weights: Path | None = typer.Option(
        None,
        "--causal-weights",
        help="Optional pre-trained causal checkpoint used to initialize the backbone.",
    ),
    corpus: Path = typer.Option(
        DEFAULT_CORPUS,
        "--corpus",
        help="Corpus used to train a tokenizer if no causal checkpoint is provided.",
    ),
    vocab_size: int = typer.Option(300, help="BPE vocabulary size without causal checkpoint."),
    context_size: int = typer.Option(128, help="Context length without causal checkpoint."),
    d_model: int = typer.Option(128, help="Hidden dimension without causal checkpoint."),
    n_heads: int = typer.Option(4, help="Heads without causal checkpoint."),
    n_layers: int = typer.Option(4, help="Layers without causal checkpoint."),
    expansion: int = typer.Option(4, help="FFN expansion without causal checkpoint."),
    dropout: float = typer.Option(0.1, help="Dropout without causal checkpoint."),
    epochs: int = typer.Option(10, help="Training epochs."),
    batch_size: int = typer.Option(16, help="Batch size."),
    lr: float = typer.Option(1e-4, help="Learning rate."),
    train_ratio: float = typer.Option(0.85, help="Train split ratio."),
    max_len: int | None = typer.Option(None, help="Max BPE tokens per annotated sentence."),
    device: str = typer.Option("auto", help="auto, cpu or cuda."),
    seed: int | None = typer.Option(None, help="Optional torch seed."),
) -> None:
    """Fine-tune a token classifier for named-entity recognition."""
    configure_logging()
    if seed is not None:
        torch.manual_seed(seed)

    resolved_device = resolve_device(device)
    data = load_ner_data(annotations)
    warnings = validate_bio_sequences(data)
    if warnings:
        console.print("[yellow]BIO warnings:[/yellow]")
        for warning in warnings[:20]:
            console.print(f"  - {warning}")
        if len(warnings) > 20:
            console.print(f"  ... {len(warnings) - 20} more warnings")

    if causal_weights is not None:
        checkpoint = torch_load(causal_weights, resolved_device)
        tokenizer = BPETokenizer.from_state(checkpoint["tokenizer_state"])
        model_config = dict(checkpoint["model_config"])
        model = NERLLM(**model_config, num_labels=NUM_LABELS).to(resolved_device)
        missing, unexpected = model.load_state_dict(checkpoint["model_state_dict"], strict=False)
        logger.info(
            f"Initialized from causal checkpoint: missing={missing}, unexpected={unexpected}"
        )
    else:
        text = load_corpus(corpus)
        tokenizer = BPETokenizer(text, vocab_size=vocab_size)
        model_config = {
            "vocab_size": tokenizer.vocab_size,
            "max_seq_len": context_size,
            "d_model": d_model,
            "n_heads": n_heads,
            "n_layers": n_layers,
            "expansion": expansion,
            "dropout": dropout,
        }
        model = NERLLM(**model_config, num_labels=NUM_LABELS).to(resolved_device)

    effective_max_len = max_len or int(model_config["max_seq_len"])
    if effective_max_len > int(model_config["max_seq_len"]):
        raise typer.BadParameter("max_len cannot exceed the model context size")

    console.print(f"NER sentences: {len(data):,} | labels: {', '.join(LABEL2ID)}")
    console.print(f"Training NER on {resolved_device}")
    history = train_ner_loop(
        model,
        data,
        tokenizer,
        epochs=epochs,
        max_len=effective_max_len,
        batch_size=batch_size,
        lr=lr,
        train_ratio=train_ratio,
    )

    save_checkpoint(
        output,
        task="ner",
        model=model,
        tokenizer=tokenizer,
        model_config={**model_config, "num_labels": NUM_LABELS},
        train_config={
            "annotations": str(annotations),
            "causal_weights": str(causal_weights) if causal_weights else None,
            "epochs": epochs,
            "batch_size": batch_size,
            "lr": lr,
            "train_ratio": train_ratio,
            "max_len": effective_max_len,
            "seed": seed,
        },
        metrics=_history_metrics(history),
        labels=LABEL2ID,
    )
    console.print(f"Saved NER checkpoint: {output}")


@app.command()
def entities(
    input_file: Path = typer.Argument(..., help="Text file to annotate."),
    weights: Path = typer.Option(DEFAULT_NER_WEIGHTS, "--weights", "-w", help="NER .pth file."),
    as_json: bool = typer.Option(False, "--json", help="Print JSON instead of TSV."),
    device: str = typer.Option("auto", help="auto, cpu or cuda."),
) -> None:
    """Print named entities found in a text file."""
    configure_logging()
    resolved_device = resolve_device(device)
    _, tokenizer, model = _load_ner_model(weights, resolved_device)
    text = input_file.read_text(encoding="utf-8-sig")
    found = predict_entities_in_text(model, tokenizer, text)

    if as_json:
        payload = [{"text": text, "type": kind} for text, kind in found]
        console.print(json.dumps(payload, ensure_ascii=True, indent=2))
        return

    if not found:
        console.print("No entities found.")
        return
    for text, kind in found:
        console.print(f"{kind}\t{text}")


@app.command("validate-ner")
def validate_ner(
    annotations: Path = typer.Option(
        DEFAULT_ANNOTATIONS,
        "--annotations",
        "-a",
        help="CoNLL/TSV annotations file or folder.",
    ),
) -> None:
    """Check that annotation files can be loaded before training."""
    data = load_ner_data(annotations)
    label_counts = Counter(label for _, labels in data for label in labels)
    token_count = sum(len(words) for words, _ in data)
    console.print(f"Sentences: {len(data):,}")
    console.print(f"Tokens: {token_count:,}")
    console.print("Labels:")
    for label, count in sorted(label_counts.items()):
        console.print(f"  {label}: {count:,}")

    warnings = validate_bio_sequences(data)
    if not warnings:
        console.print("[green]BIO transitions look valid.[/green]")
        return

    console.print("[yellow]BIO warnings:[/yellow]")
    for warning in warnings:
        console.print(f"  - {warning}")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
