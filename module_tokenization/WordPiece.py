r"""WordPiece (## continuation subwords) Demo on KL University Campus Helpdesk Text.

Run:
  .\.venv\Scripts\python.exe module_tokenization\WordPiece.py
"""

from __future__ import annotations

from pathlib import Path
from tokenizers import Tokenizer, decoders
from tokenizers.models import WordPiece
from tokenizers.pre_tokenizers import Whitespace
from tokenizers.trainers import WordPieceTrainer

CORPUS_PATH = Path(__file__).resolve().parent / "words.txt"


def main() -> None:
    tokenizer = Tokenizer(WordPiece(unk_token="[UNK]"))
    trainer = WordPieceTrainer(vocab_size=110, special_tokens=["[UNK]", "[PAD]"])
    tokenizer.pre_tokenizer = Whitespace()
    tokenizer.decoder = decoders.WordPiece()
    tokenizer.train([str(CORPUS_PATH)], trainer)
    tokenizer.enable_padding(length=16, pad_token="[PAD]")

    text = "purifier maintenance biometric electrical plumbing"
    encoded = tokenizer.encode(text)
    decoded = tokenizer.decode(encoded.ids, skip_special_tokens=False)

    print("=== WordPiece Subword Tokenizer Demo ===")
    print("Vocab Size     :", tokenizer.get_vocab_size())
    print("Input Text     :", text)
    print("Tokens         :", encoded.tokens)
    print("Token IDs      :", encoded.ids)
    print("Attention Mask :", encoded.attention_mask)
    print("Decoded Text   :", decoded)


if __name__ == "__main__":
    main()
