r"""Next-Token Decoding Strategies: Greedy, Temperature, Top-K & Top-P (Nucleus) Sampling.

Connects tokenization logits directly to Module 2 Decoder reply generation.
Run:
  .\.venv\Scripts\python.exe module_tokenization\TokenSelection.py
"""

from __future__ import annotations

import torch


def select_tokens(logits: torch.Tensor, *, temperature: float, top_k: int, top_p: float) -> tuple[list[str], list[float]]:
    vocab = ["dispatched", "assigned", "escalated", "resolved", "check", "pending"]
    scaled = logits / max(temperature, 1e-4)
    probs = torch.softmax(scaled, dim=-1)

    top_k_vals, top_k_idx = torch.topk(probs, k=min(top_k, len(vocab)))
    sorted_vals, sorted_idx = torch.sort(top_k_vals, descending=True)
    cum_probs = torch.cumsum(sorted_vals, dim=0)
    keep = cum_probs <= top_p
    keep[0] = True
    chosen_idx = top_k_idx[sorted_idx[keep]]
    return [vocab[i] for i in chosen_idx.tolist()], [round(float(probs[i]), 4) for i in chosen_idx.tolist()]


def main() -> None:
    torch.manual_seed(42)
    prefix = "Hostel-A RO technician will be"
    raw_logits = torch.tensor([2.6, 2.2, 1.4, 0.7, 0.2, -0.5])

    print(f"=== Next-Token Selection Demo ===")
    print(f"Reply Prefix: '{prefix} ...'\n")
    for name, temp, k, p in [
        ("Greedy / Deterministic", 0.2, 2, 0.60),
        ("Balanced Staff Reply", 0.7, 4, 0.90),
        ("Creative / Exploratory", 1.3, 6, 0.98),
    ]:
        toks, weights = select_tokens(raw_logits, temperature=temp, top_k=k, top_p=p)
        print(f"[{name}] temp={temp}, top_k={k}, top_p={p}")
        print("  Candidate Tokens :", toks)
        print("  Probabilities    :", weights, "\n")


if __name__ == "__main__":
    main()
