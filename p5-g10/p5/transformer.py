"""Reusable transformer backbone."""

from __future__ import annotations

import torch
import torch.nn as nn

from p5.attention import Attention


class FeedForward(nn.Module):
    """Position-wise feed-forward network used inside a transformer block."""

    def __init__(self, d_model: int, expansion: int, dropout: float):
        super().__init__()
        hidden = expansion * d_model
        self.net = nn.Sequential(
            nn.Linear(d_model, hidden),
            nn.GELU(),
            nn.Linear(hidden, d_model),
            nn.Dropout(dropout),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


class Block(nn.Module):
    """Pre-norm transformer block."""

    def __init__(
        self, max_seq_len: int, d_model: int, n_heads: int, expansion: int, dropout: float
    ):
        super().__init__()
        self.norm1 = nn.LayerNorm(d_model)
        self.attn = Attention(d_model, n_heads, max_seq_len, dropout)
        self.norm2 = nn.LayerNorm(d_model)
        self.ff = FeedForward(d_model, expansion, dropout)

    def forward(
        self,
        x: torch.Tensor,
        causal: bool = True,
        attention_mask: torch.Tensor | None = None,
    ) -> torch.Tensor:
        x = x + self.attn(self.norm1(x), causal=causal, attention_mask=attention_mask)
        x = x + self.ff(self.norm2(x))
        return x


class Transformer(nn.Module):
    """Transformer backbone that returns contextual hidden states."""

    def __init__(
        self,
        vocab_size: int,
        max_seq_len: int,
        d_model: int,
        n_heads: int,
        n_layers: int,
        expansion: int,
        dropout: float,
    ):
        super().__init__()
        self.vocab_size = vocab_size
        self.max_seq_len = max_seq_len
        self.d_model = d_model
        self.n_heads = n_heads
        self.n_layers = n_layers
        self.expansion = expansion
        self.dropout_rate = dropout

        self.tok_emb = nn.Embedding(vocab_size, d_model)
        self.pos_emb = nn.Embedding(max_seq_len, d_model)
        self.drop = nn.Dropout(dropout)
        self.blocks = nn.ModuleList(
            [Block(max_seq_len, d_model, n_heads, expansion, dropout) for _ in range(n_layers)]
        )
        self.norm = nn.LayerNorm(d_model)

    def forward(
        self,
        idx: torch.Tensor,
        causal: bool = True,
        attention_mask: torch.Tensor | None = None,
    ) -> torch.Tensor:
        _, n_tokens = idx.shape
        if n_tokens > self.max_seq_len:
            raise ValueError(f"Sequence length {n_tokens} exceeds max_seq_len={self.max_seq_len}")

        token_embeddings = self.tok_emb(idx)
        positions = torch.arange(n_tokens, device=idx.device)
        position_embeddings = self.pos_emb(positions)
        x = self.drop(token_embeddings + position_embeddings)

        for block in self.blocks:
            x = block(x, causal=causal, attention_mask=attention_mask)
        return self.norm(x)

    def config(self) -> dict[str, int | float]:
        return {
            "vocab_size": self.vocab_size,
            "max_seq_len": self.max_seq_len,
            "d_model": self.d_model,
            "n_heads": self.n_heads,
            "n_layers": self.n_layers,
            "expansion": self.expansion,
            "dropout": self.dropout_rate,
        }
