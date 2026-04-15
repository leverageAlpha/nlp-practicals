import torch
import torch.nn as nn


class Embeddings(nn.Module):
    """Embeddings de token y de posicion.

    A cada id de token le asociamos un vector.
    A cada posicion de la secuencia le asociamos otro vector.
    La salida final es la suma de ambos.
    """

    def __init__(self, vocab_size, d_model, max_seq_len):
        super().__init__()
        self.token_embeddings = nn.Embedding(vocab_size, d_model)
        self.position_embeddings = nn.Embedding(max_seq_len, d_model)

    def forward(self, x):
        # x tiene forma (batch_size, n_tokens)
        batch_size, n_tokens = x.shape

        # Posiciones: [0, 1, 2, ..., n_tokens-1]
        positions = torch.arange(n_tokens, device=x.device)

        # token_emb tiene forma (batch_size, n_tokens, d_model)
        token_emb = self.token_embeddings(x)

        # position_emb tiene forma (n_tokens, d_model)
        position_emb = self.position_embeddings(positions)

        # Sumamos embeddings de token y de posicion.
        return token_emb + position_emb.unsqueeze(0)
