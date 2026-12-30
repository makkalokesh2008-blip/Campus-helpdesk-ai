r"""Byte-Pair Encoding (BPE) Demo on KL University Campus Helpdesk Text.

Run:
  .\.venv\Scripts\python.exe module_tokenization\BPE.py
"""

from __future__ import annotations

from pathlib import Path
from tokenizers import Tokenizer
from tokenizers.models import BPE
from tokenizers.pre_tokenizers import Whitespace
from tokenizers.trainers import BpeTrainer

CORPUS_PATH = Path(__file__).resolve().parent / "words.txt"


def main() -> None:
    tokenizer = Tokenizer(BPE(unk_token="[UNK]"))
    trainer = BpeTrainer(vocab_size=90, special_tokens=["[UNK]", "[PAD]"])
    tokenizer.pre_tokenizer = Whitespace()
    tokenizer.train([str(CORPUS_PATH)], trainer)
    tokenizer.enable_padding(length=16, pad_token="[PAD]")

    text = "Hostel-A water purifier leaking electrical maintenance biometric"
    encoded = tokenizer.encode(text)
    decoded = tokenizer.decode(encoded.ids, skip_special_tokens=False)

    print("=== Byte-Pair Encoding (BPE) Demo ===")
    print("Corpus Path    :", CORPUS_PATH)
    print("Vocab Size     :", tokenizer.get_vocab_size())
    print("Input Text     :", text)
    print("Tokens         :", encoded.tokens)
    print("Token IDs      :", encoded.ids)
    print("Attention Mask :", encoded.attention_mask)
    print("Token Count    :", len(encoded.tokens))
    print("Decoded Text   :", decoded)


if __name__ == "__main__":
    main()
