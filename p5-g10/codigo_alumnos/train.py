import argparse
import time
from pathlib import Path

import torch

from data import make_dataloader
from model import TinyTransformer
from tokenizer import BPETokenizer


def load_corpus(files_path):
    """Carga y concatena todos los .txt de una carpeta."""

    files_path = Path(files_path)
    return "\n\n".join(
        path.read_text(encoding="utf-8") for path in sorted(files_path.glob("*.txt"))
    )


def resolve_device(device):
    """Resuelve el dispositivo a usar e imprime diagnóstico básico."""

    print(f"torch {torch.__version__}", flush=True)
    print(f"CUDA compilado en torch: {torch.version.cuda}", flush=True)
    print(f"torch.cuda.is_available(): {torch.cuda.is_available()}", flush=True)
    print(f"torch.cuda.device_count(): {torch.cuda.device_count()}", flush=True)

    if device == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"

    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError(
            "Has pedido --device cuda, pero torch no detecta ninguna GPU CUDA disponible"
        )

    return device


def train(
    model,
    tokens,
    seq_len=64,
    batch_size=32,
    epochs=5,
    lr=3e-4,
    device="auto",
    log_every=200,
):
    """Bucle de entrenamiento mínimo para language modeling causal."""

    device = resolve_device(device)

    model.to(device)
    dataloader = make_dataloader(tokens, seq_len, batch_size=batch_size, shuffle=True)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
    print(
        f"Entrenando en {device} con {len(dataloader)} batches por época...",
        flush=True,
    )

    for epoch in range(epochs):
        model.train()
        total_loss = 0.0
        epoch_start = time.time()
        print(f"Empezando época {epoch + 1}/{epochs}...", flush=True)

        for batch_idx, (x, y) in enumerate(dataloader, start=1):
            x = x.to(device)
            y = y.to(device)

            optimizer.zero_grad()
            _, loss = model(x, y)
            loss.backward()
            optimizer.step()

            total_loss += loss.item()

            if log_every and batch_idx % log_every == 0:
                avg_loss = total_loss / batch_idx
                print(
                    f"  batch {batch_idx}/{len(dataloader)} - loss media: {avg_loss:.4f}",
                    flush=True,
                )

        mean_loss = total_loss / len(dataloader)
        elapsed = time.time() - epoch_start
        print(
            f"Epoch {epoch + 1}/{epochs} - loss: {mean_loss:.4f} - tiempo: {elapsed:.1f}s",
            flush=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Entrena un transformer causal pequeño.")
    parser.add_argument("--corpus", default=Path(__file__).resolve().parent.parent / "resources")
    parser.add_argument("--vocab-size", type=int, default=300)
    parser.add_argument("--seq-len", type=int, default=64)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    parser.add_argument("--d-model", type=int, default=128)
    parser.add_argument("--n-heads", type=int, default=4)
    parser.add_argument("--n-layers", type=int, default=4)
    parser.add_argument("--dropout", type=float, default=0.1)
    parser.add_argument("--prompt", default="alice ")
    parser.add_argument("--max-new-tokens", type=int, default=80)
    parser.add_argument("--log-every", type=int, default=200)
    args = parser.parse_args()

    t0 = time.time()
    print(f"Cargando corpus desde {args.corpus}...", flush=True)
    text = load_corpus(args.corpus)
    print(f"Corpus cargado: {len(text):,} caracteres", flush=True)

    print(f"Entrenando tokenizer BPE con vocab_size={args.vocab_size}...", flush=True)
    tokenizer = BPETokenizer(text, vocab_size=args.vocab_size)
    print(f"Tokenizer listo: {len(tokenizer.vocab)} tokens en el vocabulario", flush=True)

    print("Tokenizando corpus...", flush=True)
    tokens = tokenizer.encode(text)
    print(f"Corpus tokenizado: {len(tokens):,} tokens", flush=True)

    model = TinyTransformer(
        vocab_size=len(tokenizer.vocab),
        d_model=args.d_model,
        n_heads=args.n_heads,
        max_seq_len=args.seq_len,
        dropout=args.dropout,
        n_layers=args.n_layers,
    )

    train(
        model,
        tokens,
        seq_len=args.seq_len,
        batch_size=args.batch_size,
        epochs=args.epochs,
        lr=args.lr,
        device=args.device,
        log_every=args.log_every,
    )

    print("Generando texto de ejemplo...", flush=True)
    prompt_tokens = tokenizer.encode(args.prompt)
    generated = model.generate(prompt_tokens, max_tokens=args.max_new_tokens)
    print(f"\nPrompt: {args.prompt}")
    print(tokenizer.decode(generated))
    print(f"\nTiempo total: {time.time() - t0:.1f}s", flush=True)
