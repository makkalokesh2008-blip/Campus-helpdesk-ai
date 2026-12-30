"""Lightweight deterministic word-level tokenizer for Module 2 PyTorch transformers."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Iterable


class VocabTokenizer:
    PAD = "<pad>"
    UNK = "<unk>"
    BOS = "<bos>"
    EOS = "<eos>"

    def __init__(self, token_to_id: dict[str, int] | None = None) -> None:
        if token_to_id is None:
            self.token_to_id = {self.PAD: 0, self.UNK: 1, self.BOS: 2, self.EOS: 3}
        else:
            self.token_to_id = dict(token_to_id)
        self.id_to_token = {v: k for k, v in self.token_to_id.items()}

    @property
    def vocab_size(self) -> int:
        return len(self.token_to_id)

    @property
    def pad_id(self) -> int:
        return self.token_to_id[self.PAD]

    @property
    def unk_id(self) -> int:
        return self.token_to_id[self.UNK]

    @property
    def bos_id(self) -> int:
        return self.token_to_id[self.BOS]

    @property
    def eos_id(self) -> int:
        return self.token_to_id[self.EOS]

    @staticmethod
    def tokenize(text: str) -> list[str]:
        return re.findall(r"[a-z0-9]+|[.,!?;:/-]", text.lower())

    @classmethod
    def fit(cls, texts: Iterable[str], max_vocab: int = 2000) -> "VocabTokenizer":
        counts: Counter[str] = Counter()
        for t in texts:
            counts.update(cls.tokenize(t))
        vocab = {cls.PAD: 0, cls.UNK: 1, cls.BOS: 2, cls.EOS: 3}
        for tok, _ in counts.most_common(max_vocab - len(vocab)):
            if tok not in vocab:
                vocab[tok] = len(vocab)
        return cls(vocab)

    def encode(
        self,
        text: str,
        *,
        max_len: int = 48,
        add_bos: bool = False,
        add_eos: bool = False,
        pad: bool = True,
    ) -> list[int]:
        ids = [self.token_to_id.get(tok, self.unk_id) for tok in self.tokenize(text)]
        if add_bos:
            ids = [self.bos_id] + ids
        if add_eos:
            ids = ids[: max_len - 1] + [self.eos_id]
        else:
            ids = ids[:max_len]
        if pad and len(ids) < max_len:
            ids = ids + [self.pad_id] * (max_len - len(ids))
        return ids

    def decode(self, ids: Iterable[int]) -> str:
        tokens: list[str] = []
        for idx in ids:
            if idx == self.eos_id:
                break
            if idx in (self.pad_id, self.bos_id):
                continue
            tokens.append(self.id_to_token.get(int(idx), self.UNK))
        text = " ".join(tokens)
        text = re.sub(r"\s+([.,!?;:])", r"\1", text)
        return text.strip()

    def to_dict(self) -> dict[str, int]:
        return dict(self.token_to_id)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.token_to_id, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "VocabTokenizer":
        return cls(json.loads(path.read_text(encoding="utf-8")))
