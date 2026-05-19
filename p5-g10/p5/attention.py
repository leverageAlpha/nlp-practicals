"""Multi-head self-attention."""

from __future__ import annotations

import math

import torch
import torch.nn as nn
from torch.nn.functional import softmax


class Attention(nn.Module):
    """Scaled multi-head self-attention with optional causal masking."""

    def __init__(self, d_model: int, n_heads: int, max_seq_len: int, dropout: float):
        super().__init__()
        if d_model % n_heads != 0:
            raise ValueError("d_model must be divisible by n_heads")

        self.n_heads = n_heads
        self.head_dim = d_model // n_heads
        self.qkv = nn.Linear(d_model, 3 * d_model)
        self.out = nn.Linear(d_model, d_model)
        self.dropout = nn.Dropout(dropout)

        mask = torch.triu(torch.full((max_seq_len, max_seq_len), float("-inf")), diagonal=1)
        self.register_buffer("causal_mask", mask)

    def forward(
        self,
        x: torch.Tensor,
        causal: bool = True,
        attention_mask: torch.Tensor | None = None,
    ) -> torch.Tensor:
        _, n_tokens, _ = x.shape

        q, k, v = self.qkv(x).tensor_split(3, dim=-1)
        q = self.split_heads(q)
        k = self.split_heads(k)
        v = self.split_heads(v)

        scores = (q @ k.transpose(-2, -1)) / math.sqrt(self.head_dim)
        if causal:
            scores = scores + self.causal_mask[:n_tokens, :n_tokens]
        if attention_mask is not None:
            key_mask = attention_mask[:, None, None, :].to(dtype=torch.bool)
            scores = scores.masked_fill(~key_mask, float("-inf"))

        weights = softmax(scores, dim=-1)
        weights = self.dropout(weights)
        context = weights @ v
        context = context.transpose(1, 2).flatten(-2)
        return self.out(context)

    def split_heads(self, x: torch.Tensor) -> torch.Tensor:
        x = x.unflatten(-1, (self.n_heads, self.head_dim))
        return x.transpose(1, 2)
