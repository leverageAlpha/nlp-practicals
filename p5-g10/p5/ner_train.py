"""Training utilities for NER fine-tuning."""

from __future__ import annotations

import time

import torch
from loguru import logger
from torch.utils.data import DataLoader

from p5.ner import NERDataset, collate_ner
from p5.tokenizer import BPETokenizer


def make_dataloaders(
    ner_data: list[tuple[list[str], list[str]]],
    tokenizer: BPETokenizer,
    *,
    max_len: int,
    batch_size: int,
    train_ratio: float,
) -> tuple[DataLoader, DataLoader]:
    split = max(1, int(train_ratio * len(ner_data)))
    if split >= len(ner_data):
        split = len(ner_data) - 1
    if split <= 0:
        raise ValueError("At least two annotated sentences are needed for train/validation")

    train_ds = NERDataset(ner_data[:split], tokenizer, max_len=max_len)
    val_ds = NERDataset(ner_data[split:], tokenizer, max_len=max_len)
    return (
        DataLoader(train_ds, batch_size=batch_size, shuffle=True, collate_fn=collate_ner),
        DataLoader(val_ds, batch_size=batch_size, shuffle=False, collate_fn=collate_ner),
    )


def run_epoch(
    model: torch.nn.Module,
    dataloader: DataLoader,
    optimizer: torch.optim.Optimizer | None = None,
) -> float:
    device = next(model.parameters()).device
    training = optimizer is not None
    model.train(training)
    total_loss = 0.0

    with torch.set_grad_enabled(training):
        for input_ids, labels, attention_mask in dataloader:
            input_ids = input_ids.to(device)
            labels = labels.to(device)
            attention_mask = attention_mask.to(device)

            if optimizer is not None:
                optimizer.zero_grad()

            _, loss = model(input_ids, labels=labels, attention_mask=attention_mask)
            if loss is None:
                raise RuntimeError("Model did not return a loss during NER training")

            if optimizer is not None:
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()

            total_loss += loss.item()

    return total_loss / len(dataloader)


def train(
    model: torch.nn.Module,
    ner_data: list[tuple[list[str], list[str]]],
    tokenizer: BPETokenizer,
    *,
    epochs: int = 10,
    max_len: int = 128,
    batch_size: int = 16,
    lr: float = 1e-4,
    train_ratio: float = 0.85,
) -> list[dict[str, float]]:
    train_dl, val_dl = make_dataloaders(
        ner_data,
        tokenizer,
        max_len=max_len,
        batch_size=batch_size,
        train_ratio=train_ratio,
    )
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

    return history
