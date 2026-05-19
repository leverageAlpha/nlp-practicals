"""Checkpoint helpers for P5 models."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import torch

from p5.tokenizer import BPETokenizer


def torch_load(path: str | Path, device: str | torch.device) -> dict[str, Any]:
    """Load a checkpoint across PyTorch versions."""
    try:
        return torch.load(path, map_location=device, weights_only=False)
    except TypeError:
        return torch.load(path, map_location=device)


def save_checkpoint(
    path: str | Path,
    *,
    task: str,
    model: torch.nn.Module,
    tokenizer: BPETokenizer,
    model_config: dict[str, Any],
    train_config: dict[str, Any],
    metrics: dict[str, Any],
    labels: dict[str, int] | None = None,
) -> None:
    checkpoint_path = Path(path)
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "task": task,
        "model_state_dict": model.state_dict(),
        "model_config": model_config,
        "tokenizer_state": tokenizer.to_state(),
        "train_config": train_config,
        "metrics": metrics,
    }
    if labels is not None:
        payload["labels"] = labels
    torch.save(payload, checkpoint_path)
