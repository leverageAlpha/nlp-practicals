"""NER model, data loading and BPE alignment."""

from __future__ import annotations

import re
from pathlib import Path

import torch
import torch.nn as nn
from torch.nn.functional import cross_entropy
from torch.utils.data import Dataset

from p5.tokenizer import BPETokenizer
from p5.transformer import Transformer

LABELS = (
    "O",
    "B-PER",
    "I-PER",
    "B-LOC",
    "I-LOC",
    "B-ORG",
    "I-ORG",
    "B-MISC",
    "I-MISC",
)
LABEL2ID = {label: index for index, label in enumerate(LABELS)}
ID2LABEL = {index: label for label, index in LABEL2ID.items()}
NUM_LABELS = len(LABELS)


def align_to_bpe(
    words: list[str],
    word_labels: list[str],
    tokenizer: BPETokenizer,
) -> tuple[list[int], list[str]]:
    """Align word-level BIO labels to BPE sub-tokens."""
    token_ids: list[int] = []
    token_labels: list[str] = []
    space_ids = tokenizer.encode(" ")

    for index, (word, label) in enumerate(zip(words, word_labels, strict=True)):
        if index > 0:
            token_ids.extend(space_ids)
            token_labels.extend(["O"] * len(space_ids))

        word_ids = tokenizer.encode(word)
        if not word_ids:
            continue

        token_ids.extend(word_ids)
        if label.startswith("B-"):
            inside = "I-" + label[2:]
            token_labels.append(label)
            token_labels.extend([inside] * (len(word_ids) - 1))
        else:
            token_labels.extend([label] * len(word_ids))

    return token_ids, token_labels


class NERLLM(Transformer):
    """Transformer with a token-classification head for BIO NER."""

    def __init__(
        self,
        vocab_size: int,
        max_seq_len: int,
        d_model: int,
        n_heads: int,
        n_layers: int,
        expansion: int,
        dropout: float,
        num_labels: int = NUM_LABELS,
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
        self.num_labels = num_labels
        self.ner_head = nn.Linear(d_model, num_labels)

    def forward(
        self,
        input_ids: torch.Tensor,
        labels: torch.Tensor | None = None,
        attention_mask: torch.Tensor | None = None,
    ) -> tuple[torch.Tensor, torch.Tensor | None]:
        hidden = super().forward(input_ids, causal=False, attention_mask=attention_mask)
        logits = self.ner_head(hidden)
        loss = None
        if labels is not None:
            loss = cross_entropy(
                logits.flatten(0, 1),
                labels.flatten(),
                ignore_index=-100,
            )
        return logits, loss

    @torch.no_grad()
    def predict_entities(self, words: list[str], tokenizer: BPETokenizer) -> list[tuple[str, str]]:
        """Predict entities for one chunk of already split words."""
        self.eval()
        ids, _ = align_to_bpe(words, ["O"] * len(words), tokenizer)
        if not ids:
            return []

        device = next(self.parameters()).device
        input_ids = torch.tensor([ids], dtype=torch.long, device=device)
        attention_mask = torch.ones_like(input_ids)
        logits, _ = self(input_ids, attention_mask=attention_mask)
        pred_labels = [ID2LABEL[int(pred)] for pred in logits.argmax(-1)[0].tolist()]

        entities: list[tuple[str, str]] = []
        index = 0
        while index < len(ids):
            label = pred_labels[index]
            if label == "O":
                index += 1
                continue

            kind = label.split("-", maxsplit=1)[1]
            end = index + 1
            while end < len(ids) and pred_labels[end] == f"I-{kind}":
                end += 1

            text = tokenizer.decode(ids[index:end]).strip()
            if text:
                entities.append((text, kind))
            index = end

        return entities


class NERDataset(Dataset):
    """Dataset that aligns word-level BIO data to BPE tokens."""

    def __init__(
        self,
        ner_data: list[tuple[list[str], list[str]]],
        tokenizer: BPETokenizer,
        max_len: int = 128,
    ):
        self.samples: list[tuple[torch.Tensor, torch.Tensor]] = []
        for words, labels in ner_data:
            ids, token_labels = align_to_bpe(words, labels, tokenizer)
            ids = ids[:max_len]
            token_labels = token_labels[:max_len]
            if not ids:
                continue
            self.samples.append(
                (
                    torch.tensor(ids, dtype=torch.long),
                    torch.tensor([LABEL2ID[label] for label in token_labels], dtype=torch.long),
                )
            )

        if not self.samples:
            raise ValueError("No NER samples could be built from the annotation file")

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
        return self.samples[idx]


def collate_ner(
    batch: list[tuple[torch.Tensor, torch.Tensor]],
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Pad a NER batch and return input ids, labels and attention mask."""
    xs, ys = zip(*batch, strict=True)
    max_len = max(len(x) for x in xs)
    padded_x = torch.zeros(len(xs), max_len, dtype=torch.long)
    padded_y = torch.full((len(ys), max_len), -100, dtype=torch.long)
    attention_mask = torch.zeros(len(xs), max_len, dtype=torch.long)
    for index, (x, y) in enumerate(zip(xs, ys, strict=True)):
        padded_x[index, : len(x)] = x
        padded_y[index, : len(y)] = y
        attention_mask[index, : len(x)] = 1
    return padded_x, padded_y, attention_mask


def load_ner_data(path: str | Path) -> list[tuple[list[str], list[str]]]:
    """Load CoNLL-style annotations from a file or every .conll/.tsv file in a directory."""
    annotation_path = Path(path)
    if not annotation_path.exists():
        raise FileNotFoundError(f"Annotation path does not exist: {annotation_path}")

    files = [annotation_path]
    if annotation_path.is_dir():
        files = sorted(annotation_path.glob("*.conll")) + sorted(annotation_path.glob("*.tsv"))
    if not files:
        raise FileNotFoundError(f"No .conll or .tsv annotation files found in {annotation_path}")

    data: list[tuple[list[str], list[str]]] = []
    for file in files:
        data.extend(_load_ner_file(file))
    return data


def _load_ner_file(path: Path) -> list[tuple[list[str], list[str]]]:
    sentences: list[tuple[list[str], list[str]]] = []
    words: list[str] = []
    labels: list[str] = []

    for line_number, raw_line in enumerate(
        path.read_text(encoding="utf-8-sig").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line:
            if words:
                sentences.append((words, labels))
                words, labels = [], []
            continue
        if line.startswith("#"):
            continue

        parts = line.split()
        if len(parts) < 2:
            raise ValueError(f"{path}:{line_number} must contain a token and a BIO label")
        word, label = parts[0], parts[-1]
        if label not in LABEL2ID:
            raise ValueError(f"{path}:{line_number} has unsupported label {label!r}")
        words.append(word)
        labels.append(label)

    if words:
        sentences.append((words, labels))
    return sentences


def validate_bio(data: list[tuple[list[str], list[str]]]) -> list[str]:
    """Return warnings for suspicious BIO transitions."""
    warnings: list[str] = []
    for sent_index, (_, labels) in enumerate(data, start=1):
        previous_kind = None
        for token_index, label in enumerate(labels, start=1):
            if label == "O":
                previous_kind = None
                continue

            prefix, kind = label.split("-", maxsplit=1)
            if prefix == "B":
                previous_kind = kind
                continue

            if previous_kind != kind:
                warnings.append(
                    f"sentence {sent_index}, token {token_index}: {label} without matching B-{kind}"
                )
            previous_kind = kind
    return warnings


def simple_word_tokenize(text: str) -> list[str]:
    """Split text into words and punctuation without external dependencies."""
    return re.findall(r"\w+|[^\w\s]", text, flags=re.UNICODE)


def chunk_words_for_model(
    words: list[str],
    tokenizer: BPETokenizer,
    max_seq_len: int,
) -> list[list[str]]:
    chunks: list[list[str]] = []
    current: list[str] = []

    for word in words:
        candidate = [*current, word]
        ids, _ = align_to_bpe(candidate, ["O"] * len(candidate), tokenizer)
        if current and len(ids) > max_seq_len:
            chunks.append(current)
            current = [word]
        else:
            current = candidate

    if current:
        chunks.append(current)
    return chunks


def predict_entities_in_text(
    model: NERLLM,
    tokenizer: BPETokenizer,
    text: str,
) -> list[tuple[str, str]]:
    words = simple_word_tokenize(text)
    entities: list[tuple[str, str]] = []
    for chunk in chunk_words_for_model(words, tokenizer, model.max_seq_len):
        entities.extend(model.predict_entities(chunk, tokenizer))
    return entities
