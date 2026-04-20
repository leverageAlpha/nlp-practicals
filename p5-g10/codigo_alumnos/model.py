import torch
import torch.nn as nn
from torch.nn.functional import cross_entropy, softmax

from block import TransformerBlock
from embeddings import Embeddings


class TinyTransformer(nn.Module):
    """Modelo para predecir el siguiente token.

    Estructura:
    1. Embeddings
    2. Varios bloques Transformer
    3. Capa lineal final para sacar logits
    """

    def __init__(self, vocab_size, d_model, n_heads, max_seq_len, dropout, n_layers):
        super().__init__()
        self.embeddings = Embeddings(vocab_size, d_model, max_seq_len)
        self.blocks = nn.ModuleList(
            [
                TransformerBlock(d_model, n_heads, max_seq_len, dropout)
                for _ in range(n_layers)
            ]
        )
        self.output = nn.Linear(d_model, vocab_size)

    def forward(self, x, targets=None):
        x = self.embeddings(x)

        for block in self.blocks:
            x = block(x)

        logits = self.output(x)

        if targets is None:
            return logits, None

        loss = cross_entropy(logits.flatten(0, 1), targets.flatten())
        return logits, loss

    @torch.no_grad()
    def generate(self, prompt, max_tokens=100, temperature=0.8):
        """Genera nuevos tokens a partir de un prompt de ids."""

        self.eval()
        device = next(self.parameters()).device
        window_size = self.embeddings.position_embeddings.num_embeddings
        window = torch.tensor([prompt[-window_size:]], dtype=torch.long, device=device)
        generated = []

        for _ in range(max_tokens):
            logits, _ = self(window)
            next_token_logits = logits[:, -1, :]
            next_token_probs = softmax(next_token_logits / temperature, dim=-1)
            next_token = torch.multinomial(next_token_probs, num_samples=1)
            generated.append(next_token.item())
            window = torch.cat([window, next_token], dim=1)[:, -window_size:]

        return generated
