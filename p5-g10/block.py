import torch.nn as nn

from attention import Attention


class TransformerBlock(nn.Module):
    """Bloque Transformer muy simple.

    Tiene dos partes:
    1. Auto-atencion
    2. Red feed-forward

    En ambos casos usamos conexion residual y layer norm.
    """

    def __init__(self, d_model, n_heads, max_seq_len, dropout):
        super().__init__()
        self.attention = Attention(d_model, n_heads, max_seq_len, dropout)
        self.norm1 = nn.LayerNorm(d_model)
        self.ff = nn.Sequential(
            nn.Linear(d_model, 4 * d_model),
            nn.ReLU(),
            nn.Linear(4 * d_model, d_model),
            nn.Dropout(dropout),
        )
        self.norm2 = nn.LayerNorm(d_model)

    def forward(self, x):
        # Primer bloque: atencion + residual + normalizacion
        x = x + self.attention(x, causal=True)
        x = self.norm1(x)

        # Segundo bloque: feed-forward + residual + normalizacion
        x = x + self.ff(x)
        x = self.norm2(x)

        return x
