r"""SentencePiece (BPE vs Unigram) Demo on KL University Campus Helpdesk Corpus.

Run:
  .\.venv\Scripts\python.exe module_tokenization\SentencePiece.py
"""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CORPUS_PATH = BASE_DIR / "words.txt"
ARTIFACTS_DIR = BASE_DIR / "artifacts"


def main() -> None:
    try:
        import sentencepiece as spm
    except ImportError:
        print("[SKIP] sentencepiece is not installed. Run: uv pip install sentencepiece")
        return

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    text = "Hostel-B water purifier leaking electrical sparking Central Mess"
    max_length = 18

    for algo in ("bpe", "unigram"):
        print("=" * 56)
        print(f"SentencePiece Algorithm: {algo.upper()}")
        print("=" * 56)
        prefix = str(ARTIFACTS_DIR / f"spm_{algo}")
        spm.SentencePieceTrainer.train(
            input=str(CORPUS_PATH),
            model_prefix=prefix,
            vocab_size=90,
            model_type=algo,
            hard_vocab_limit=False,
            pad_id=1,
            unk_id=0,
            pad_piece="[PAD]",
            unk_piece="[UNK]",
            bos_id=-1,
            eos_id=-1,
            minloglevel=2,
        )

        sp = spm.SentencePieceProcessor()
        sp.load(f"{prefix}.model")
        tokens = sp.encode(text, out_type=str)[:max_length]
        token_ids = sp.encode(text, out_type=int)[:max_length]
        pad_count = max(0, max_length - len(tokens))
        mask = [1] * len(tokens) + [0] * pad_count
        tokens = tokens + ["[PAD]"] * pad_count
        token_ids = token_ids + [sp.pad_id()] * pad_count

        print("Tokens         :", tokens)
        print("Token IDs      :", token_ids)
        print("Attention Mask :", mask)
        print("Decoded Text   :", sp.decode([i for i in token_ids if i != sp.pad_id()]))
        print()


if __name__ == "__main__":
    main()
