import torch
from torch.utils.data import DataLoader, Dataset


class TextDataset(Dataset):
    """Dataset para predecir el siguiente token con ventana deslizante."""

    def __init__(self, tokens, seq_len):
        self.data = torch.tensor(tokens, dtype=torch.long)
        self.seq_len = seq_len
        if len(self.data) <= seq_len:
            raise ValueError(
                "La secuencia de entrenamiento debe ser más corta que el número de tokens"
            )

    def __len__(self):
        return len(self.data) - self.seq_len

    def __getitem__(self, idx):
        x = self.data[idx : idx + self.seq_len]
        y = self.data[idx + 1 : idx + self.seq_len + 1]
        return x, y


def make_dataloader(tokens, seq_len, batch_size=32, shuffle=True):
    """Crea un dataloader sencillo a partir de una lista de ids de token."""

    dataset = TextDataset(tokens, seq_len)
    return DataLoader(dataset, batch_size=batch_size, shuffle=shuffle)
