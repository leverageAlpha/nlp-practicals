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


def train(
    model,
    tokens,
    seq_len=64,
    batch_size=32,
    epochs=5,
    lr=3e-4,
    device=None,
):
    """Bucle de entrenamiento mínimo para language modeling causal."""

    if device is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"

    model.to(device)
    dataloader = make_dataloader(tokens, seq_len, batch_size=batch_size, shuffle=True)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)

    for epoch in range(epochs):
        model.train()
        total_loss = 0.0

        for x, y in dataloader:
            x = x.to(device)
            y = y.to(device)

            optimizer.zero_grad()
            _, loss = model(x, y)
            loss.backward()
            optimizer.step()

            total_loss += loss.item()

        mean_loss = total_loss / len(dataloader)
        print(f"Epoch {epoch + 1}/{epochs} - loss: {mean_loss:.4f}")


if __name__ == "__main__":
    resources_path = Path(__file__).resolve().parent.parent / "resources"

    text = load_corpus(resources_path)
    tokenizer = BPETokenizer(text, vocab_size=300)
    tokens = tokenizer.encode(text)

    model = TinyTransformer(
        vocab_size=len(tokenizer.vocab),
        d_model=128,
        n_heads=4,
        max_seq_len=64,
        dropout=0.1,
        n_layers=4,
    )

    train(model, tokens, seq_len=64, batch_size=32, epochs=5, lr=3e-4)
