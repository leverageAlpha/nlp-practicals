"""Causal language model built on top of the transformer backbone."""

from __future__ import annotations

import torch
import torch.nn as nn
from torch.nn.functional import cross_entropy, softmax

from p5.transformer import Transformer


class CausalLLM(Transformer):
    """Transformer with a language-modeling head for next-token prediction."""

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
        super().__init__(
            vocab_size=vocab_size,
            max_seq_len=max_seq_len,
            d_model=d_model,
            n_heads=n_heads,
            n_layers=n_layers,
            expansion=expansion,
            dropout=dropout,
        )
        self.lm_head = nn.Linear(d_model, vocab_size, bias=False)
        self.lm_head.weight = self.tok_emb.weight

    def forward(
        self,
        idx: torch.Tensor,
        targets: torch.Tensor | None = None,
    ) -> tuple[torch.Tensor, torch.Tensor | None]:
        hidden = super().forward(idx, causal=True)
        logits = self.lm_head(hidden)

        if targets is None:
            return logits, None

        loss = cross_entropy(logits.flatten(0, 1), targets.flatten())
        return logits, loss

    @torch.no_grad()
    def generate(
        self,
        prompt: list[int],
        max_tokens: int = 200,
        temperature: float = 0.8,
        top_k: int | None = None,
    ) -> list[int]:
        """Generate token ids from a tokenized prompt."""
        if temperature <= 0:
            raise ValueError("temperature must be greater than zero")
        if not prompt:
            prompt = [0]

        self.eval()
        device = next(self.parameters()).device
        window = torch.tensor(
            [prompt[-self.max_seq_len :]],
            dtype=torch.long,
            device=device,
        )

        generated: list[int] = []
        for _ in range(max_tokens):
            logits, _ = self(window)
            next_token_logits = logits[:, -1, :] / temperature
            if top_k is not None and top_k > 0:
                values, _ = torch.topk(next_token_logits, min(top_k, next_token_logits.size(-1)))
                cutoff = values[:, [-1]]
                next_token_logits = next_token_logits.masked_fill(
                    next_token_logits < cutoff,
                    float("-inf"),
                )
            probs = softmax(next_token_logits, dim=-1)
            next_token = torch.multinomial(probs, num_samples=1)
            generated.append(next_token.item())
            window = torch.cat([window, next_token], dim=1)[:, -self.max_seq_len :]

        return generated
