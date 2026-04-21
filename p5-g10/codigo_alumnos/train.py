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


def make_train_val_dataloaders(tokens, seq_len, batch_size, train_ratio):
    """Separa tokens en train/val y crea ambos dataloaders."""

    split = int(train_ratio * len(tokens))
    train_tokens = tokens[:split]
    val_tokens = tokens[split:]

    if len(train_tokens) <= seq_len or len(val_tokens) <= seq_len:
        raise ValueError(
            "No hay suficientes tokens para train/val con el seq_len y train_ratio elegidos"
        )

    train_dl = make_dataloader(train_tokens, seq_len, batch_size=batch_size, shuffle=True)
    val_dl = make_dataloader(val_tokens, seq_len, batch_size=batch_size, shuffle=False)
    return train_dl, val_dl


@torch.no_grad()
def evaluate(model, dataloader, device):
    """Evalúa el modelo en validación y devuelve la loss media."""

    model.eval()
    total_loss = 0.0

    for x, y in dataloader:
        x = x.to(device)
        y = y.to(device)
        _, loss = model(x, y)
        total_loss += loss.item()

    return total_loss / len(dataloader)


def save_checkpoint(
    checkpoint_path,
    model,
    tokenizer,
    model_config,
    train_config,
    epoch,
    train_loss,
    val_loss,
):
    """Guarda un checkpoint reutilizable para generación posterior."""

    checkpoint_path = Path(checkpoint_path)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "model_config": model_config,
            "tokenizer_state": tokenizer.to_state(),
            "train_config": train_config,
            "epoch": epoch,
            "train_loss": train_loss,
            "val_loss": val_loss,
        },
        checkpoint_path,
    )


def train(
    model,
    tokenizer,
    tokens,
    seq_len=64,
    batch_size=32,
    epochs=5,
    lr=3e-4,
    device="auto",
    log_every=200,
    train_ratio=0.9,
    checkpoint_path=None,
):
    """Bucle de entrenamiento mínimo para language modeling causal."""

    device = resolve_device(device)

    model.to(device)
    train_dl, val_dl = make_train_val_dataloaders(tokens, seq_len, batch_size, train_ratio)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)
    model_config = {
        "vocab_size": len(tokenizer.vocab),
        "d_model": model.embeddings.token_embeddings.embedding_dim,
        "n_heads": model.blocks[0].attention.n_heads,
        "max_seq_len": model.embeddings.position_embeddings.num_embeddings,
        "dropout": model.blocks[0].attention.dropout.p,
        "n_layers": len(model.blocks),
    }
    train_config = {
        "seq_len": seq_len,
        "batch_size": batch_size,
        "epochs": epochs,
        "lr": lr,
        "train_ratio": train_ratio,
    }
    print(
        f"Entrenando en {device} con {len(train_dl)} batches train y {len(val_dl)} batches val por época...",
        flush=True,
    )
    best_val_loss = float("inf")

    for epoch in range(epochs):
        model.train()
        total_loss = 0.0
        epoch_start = time.time()
        print(f"Empezando época {epoch + 1}/{epochs}...", flush=True)

        for batch_idx, (x, y) in enumerate(train_dl, start=1):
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
                    f"  batch {batch_idx}/{len(train_dl)} - train loss media: {avg_loss:.4f}",
                    flush=True,
                )

        train_loss = total_loss / len(train_dl)
        val_loss = evaluate(model, val_dl, device)
        elapsed = time.time() - epoch_start
        print(
            f"Epoch {epoch + 1}/{epochs} - train: {train_loss:.4f} - val: {val_loss:.4f} - tiempo: {elapsed:.1f}s",
            flush=True,
        )

        if checkpoint_path and val_loss < best_val_loss:
            best_val_loss = val_loss
            save_checkpoint(
                checkpoint_path,
                model,
                tokenizer,
                model_config,
                train_config,
                epoch + 1,
                train_loss,
                val_loss,
            )
            print(f"Checkpoint guardado en {checkpoint_path}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Entrena un transformer causal pequeño.")
    parser.add_argument("--corpus", default=Path(__file__).resolve().parent.parent / "resources")
    parser.add_argument("--vocab-size", type=int, default=300)
    parser.add_argument("--seq-len", type=int, default=64)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--epochs", type=int, default=5)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    parser.add_argument("--train-ratio", type=float, default=0.9)
    parser.add_argument(
        "--checkpoint",
        default=Path(__file__).resolve().parent / "checkpoints" / "tiny_transformer.pt",
    )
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
        tokenizer,
        tokens,
        seq_len=args.seq_len,
        batch_size=args.batch_size,
        epochs=args.epochs,
        lr=args.lr,
        device=args.device,
        log_every=args.log_every,
        train_ratio=args.train_ratio,
        checkpoint_path=args.checkpoint,
    )

    print("Generando texto de ejemplo...", flush=True)
    prompt_tokens = tokenizer.encode(args.prompt)
    generated = model.generate(prompt_tokens, max_tokens=args.max_new_tokens)
    print(f"\nPrompt: {args.prompt}")
    print(tokenizer.decode(generated))
    print(f"\nTiempo total: {time.time() - t0:.1f}s", flush=True)
