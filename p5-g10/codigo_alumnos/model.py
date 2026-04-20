import torch.nn as nn
from torch.nn.functional import cross_entropy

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
