"""Minimal character-level BPE tokenizer used by the P5 models."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class TokenizerState:
    vocab: list[str]
    merges: list[tuple[tuple[int, int], int]]


class BPETokenizer:
    """Small BPE tokenizer trained on a text corpus.

    The initial vocabulary is made of the characters present in the corpus.
    Training repeatedly merges the most common adjacent pair until reaching the
    requested vocabulary size or until there are no more pairs to merge.
    """

    def __init__(self, text: str, vocab_size: int = 300):
        if not text:
            raise ValueError("Cannot train a tokenizer on an empty corpus")
        if vocab_size <= 0:
            raise ValueError("vocab_size must be positive")

        self.vocab = sorted(set(text))
        self.tok2id = {tok: i for i, tok in enumerate(self.vocab)}
        self.merges: list[tuple[tuple[int, int], int]] = []

        tokens = [self.tok2id[char] for char in text]
        for new_id in range(len(self.vocab), vocab_size):
            pairs = Counter(zip(tokens, tokens[1:], strict=False))
            if not pairs:
                break

            best_pair = pairs.most_common(1)[0][0]
            new_token = self.vocab[best_pair[0]] + self.vocab[best_pair[1]]
            self.tok2id[new_token] = new_id
            self.vocab.append(new_token)
            self.merges.append((best_pair, new_id))
            tokens = self._apply_merge(tokens, best_pair[0], best_pair[1], new_id)

    def __len__(self) -> int:
        return len(self.vocab)

    @property
    def vocab_size(self) -> int:
        return len(self.vocab)

    @staticmethod
    def _apply_merge(tokens: list[int], left: int, right: int, new_id: int) -> list[int]:
        merged: list[int] = []
        index = 0
        while index < len(tokens):
            if index < len(tokens) - 1 and tokens[index] == left and tokens[index + 1] == right:
                merged.append(new_id)
                index += 2
            else:
                merged.append(tokens[index])
                index += 1
        return merged

    def encode(self, text: str) -> list[int]:
        """Encode text using the learned merges."""
        if not text:
            return []

        unknown_id = 0
        tokens = [self.tok2id.get(char, unknown_id) for char in text]
        for (left, right), new_id in self.merges:
            tokens = self._apply_merge(tokens, left, right, new_id)
        return tokens

    def decode(self, ids: Iterable[int]) -> str:
        """Decode token ids back into text."""
        return "".join(self.vocab[int(token_id)] for token_id in ids)

    def to_state(self) -> dict[str, object]:
        """Return a serializable tokenizer state for checkpoints."""
        return {"vocab": self.vocab, "merges": self.merges}

    @classmethod
    def from_state(cls, state: dict[str, object]) -> BPETokenizer:
        """Rebuild a tokenizer from a state saved in a checkpoint."""
        tokenizer = cls.__new__(cls)
        tokenizer.vocab = list(state["vocab"])
        tokenizer.tok2id = {token: index for index, token in enumerate(tokenizer.vocab)}
        tokenizer.merges = [(tuple(pair), int(new_id)) for pair, new_id in state.get("merges", [])]
        return tokenizer

    def __repr__(self) -> str:
        preview = [token.replace("\n", "\\n").replace(" ", "_") for token in self.vocab[:40]]
        suffix = "..." if len(self.vocab) > len(preview) else ""
        return f"BPETokenizer(vocab_size={len(self.vocab)}, preview={preview}{suffix})"
