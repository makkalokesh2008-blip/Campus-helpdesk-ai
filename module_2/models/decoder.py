"""Custom PyTorch Decoder-Only Causal Transformer LM for Helpdesk Reply Drafting."""

from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.functional as F

from module_2.models.encoder import PositionalEncoding


class CausalDecoderBlock(nn.Module):
    def __init__(self, d_model: int, n_heads: int, d_ff: int, dropout: float = 0.1) -> None:
        super().__init__()
        self.attn = nn.MultiheadAttention(d_model, n_heads, dropout=dropout, batch_first=True)
        self.norm1 = nn.LayerNorm(d_model)
        self.ff = nn.Sequential(
            nn.Linear(d_model, d_ff),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(d_ff, d_model),
        )
        self.norm2 = nn.LayerNorm(d_model)
        self.drop = nn.Dropout(dropout)

    def forward(self, x: torch.Tensor, attn_mask: torch.Tensor) -> torch.Tensor:
        attn_out, _ = self.attn(x, x, x, attn_mask=attn_mask, need_weights=False)
        x = self.norm1(x + self.drop(attn_out))
        return self.norm2(x + self.drop(self.ff(x)))


class HelpdeskDecoderLM(nn.Module):
    """Causal decoder-only Transformer with temperature, top_k, and top_p sampling."""

    def __init__(
        self,
        vocab_size: int,
        d_model: int = 96,
        n_heads: int = 4,
        num_layers: int = 2,
        d_ff: int = 192,
        max_len: int = 64,
        pad_id: int = 0,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.pad_id = pad_id
        self.max_len = max_len
        self.embed = nn.Embedding(vocab_size, d_model, padding_idx=pad_id)
        self.pos = PositionalEncoding(d_model, max_len=max_len)
        self.layers = nn.ModuleList(
            [CausalDecoderBlock(d_model, n_heads, d_ff, dropout=dropout) for _ in range(num_layers)]
        )
        self.ln_f = nn.LayerNorm(d_model)
        self.lm_head = nn.Linear(d_model, vocab_size)

    def forward(self, input_ids: torch.Tensor) -> torch.Tensor:
        seq_len = input_ids.size(1)
        causal_mask = torch.triu(
            torch.ones(seq_len, seq_len, device=input_ids.device, dtype=torch.bool),
            diagonal=1,
        )
        x = self.pos(self.embed(input_ids))
        for layer in self.layers:
            x = layer(x, attn_mask=causal_mask)
        return self.lm_head(self.ln_f(x))

    @torch.inference_mode()
    def generate(
        self,
        prompt_ids: torch.Tensor,
        *,
        max_new_tokens: int = 24,
        temperature: float = 0.7,
        top_k: int = 15,
        top_p: float = 0.9,
        eos_id: int = 3,
    ) -> torch.Tensor:
        self.eval()
        out = prompt_ids.clone()
        temp = max(0.05, float(temperature))

        for _ in range(max_new_tokens):
            ctx = out[:, -self.max_len :]
            logits = self.forward(ctx)[:, -1, :] / temp

            if top_k > 0 and top_k < logits.size(-1):
                kth_vals, _ = torch.topk(logits, top_k)
                min_kth = kth_vals[:, -1].unsqueeze(-1)
                logits = torch.where(logits < min_kth, torch.full_like(logits, float("-inf")), logits)

            if 0.0 < top_p < 1.0:
                sorted_logits, sorted_indices = torch.sort(logits, descending=True)
                cumulative_probs = torch.cumsum(F.softmax(sorted_logits, dim=-1), dim=-1)
                sorted_mask = cumulative_probs > top_p
                sorted_mask[..., 1:] = sorted_mask[..., :-1].clone()
                sorted_mask[..., 0] = False
                indices_to_remove = sorted_mask.scatter(1, sorted_indices, sorted_mask)
                logits = logits.masked_fill(indices_to_remove, float("-inf"))

            probs = F.softmax(logits, dim=-1)
            next_tok = torch.multinomial(probs, num_samples=1)
            out = torch.cat([out, next_tok], dim=1)
            if int(next_tok[0, 0].item()) == eos_id:
                break
        return out
