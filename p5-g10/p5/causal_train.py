"""Training utilities for the causal language model."""

from __future__ import annotations

import time

import torch
from loguru import logger
from torch.utils.data import DataLoader, Dataset


class TextDataset(Dataset):
    """Sliding-window dataset for next-token prediction."""

    def __init__(self, data: list[int] | torch.Tensor, seq_len: int):
        self.data = torch.as_tensor(data, dtype=torch.long)
        self.seq_len = seq_len
        if len(self.data) <= seq_len:
            raise ValueError("Not enough tokens to build a language-modeling dataset")

    def __len__(self) -> int:
        return len(self.data) - self.seq_len

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
        x = self.data[idx : idx + self.seq_len]
        y = self.data[idx + 1 : idx + self.seq_len + 1]
        return x, y


def make_dataloaders(
    tokens: list[int],
    context_size: int,
    batch_size: int,
    train_ratio: float = 0.9,
) -> tuple[DataLoader, DataLoader]:
    data = torch.tensor(tokens, dtype=torch.long)
    split = int(train_ratio * len(data))
    train_data = data[:split]
    val_data = data[split:]
    if len(train_data) <= context_size or len(val_data) <= context_size:
        raise ValueError(
            "Not enough tokens for train/validation with this context_size and train_ratio"
        )

    train_ds = TextDataset(train_data, context_size)
    val_ds = TextDataset(val_data, context_size)
    logger.info(f"Train: {len(train_ds):,} samples, Val: {len(val_ds):,} samples")
    return (
        DataLoader(train_ds, batch_size=batch_size, shuffle=True),
        DataLoader(val_ds, batch_size=batch_size, shuffle=False),
    )


def run_epoch(
    model: torch.nn.Module,
    dataloader: DataLoader,
    optimizer: torch.optim.Optimizer | None = None,
) -> float:
    total_loss = 0.0
    device = next(model.parameters()).device
    training = optimizer is not None
    model.train(training)

    with torch.set_grad_enabled(training):
        for x, y in dataloader:
            x = x.to(device)
            y = y.to(device)

            if optimizer is not None:
                optimizer.zero_grad()

            _, loss = model(x, y)
            if loss is None:
                raise RuntimeError("Model did not return a loss during training")

            if optimizer is not None:
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()

            total_loss += loss.item()

    return total_loss / len(dataloader)


def train(
    model: torch.nn.Module,
    tokens: list[int],
    *,
    epochs: int = 5,
    context_size: int = 128,
    batch_size: int = 64,
    lr: float = 3e-4,
    train_ratio: float = 0.9,
) -> list[dict[str, float]]:
    """Train a causal LM and return per-epoch metrics."""
    train_dl, val_dl = make_dataloaders(tokens, context_size, batch_size, train_ratio)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr)

    history: list[dict[str, float]] = []
    started = time.time()
    for epoch in range(epochs):
        train_loss = run_epoch(model, train_dl, optimizer)
        val_loss = run_epoch(model, val_dl)
        elapsed = time.time() - started
        logger.info(
            f"Epoch {epoch + 1}/{epochs} | train={train_loss:.4f} | "
            f"val={val_loss:.4f} | time={elapsed:.1f}s"
        )
        history.append({"epoch": epoch + 1, "train_loss": train_loss, "val_loss": val_loss})

    logger.info(f"Training finished in {time.time() - started:.1f}s")
    return history
