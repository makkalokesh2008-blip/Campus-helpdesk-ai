"""Custom PyTorch Encoder-Only Transformer for Complaint Category & Urgency Classification."""

from __future__ import annotations

import math
import torch
import torch.nn as nn


class PositionalEncoding(nn.Module):
    def __init__(self, d_model: int, max_len: int = 128) -> None:
        super().__init__()
        pe = torch.zeros(max_len, d_model)
        position = torch.arange(0, max_len, dtype=torch.float).unsqueeze(1)
        div_term = torch.exp(torch.arange(0, d_model, 2).float() * (-math.log(10000.0) / d_model))
        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(position * div_term)
        self.register_buffer("pe", pe.unsqueeze(0))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x + self.pe[:, : x.size(1), :]


class EncoderBlock(nn.Module):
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

    def forward(self, x: torch.Tensor, key_padding_mask: torch.Tensor | None = None) -> torch.Tensor:
        attn_out, _ = self.attn(x, x, x, key_padding_mask=key_padding_mask, need_weights=False)
        x = self.norm1(x + self.drop(attn_out))
        ff_out = self.ff(x)
        return self.norm2(x + self.drop(ff_out))


class HelpdeskEncoderClassifier(nn.Module):
    """Multi-head self-attention encoder predicting 9 complaint categories and 4 urgency levels."""

    def __init__(
        self,
        vocab_size: int,
        num_categories: int = 9,
        num_urgencies: int = 4,
        d_model: int = 128,
        n_heads: int = 4,
        num_layers: int = 3,
        d_ff: int = 256,
        max_len: int = 48,
        pad_id: int = 0,
        dropout: float = 0.2,
    ) -> None:
        super().__init__()
        self.pad_id = pad_id
        self.d_model = d_model
        self.n_heads = n_heads
        self.num_layers = num_layers
        self.d_ff = d_ff
        self.embed = nn.Embedding(vocab_size, d_model, padding_idx=pad_id)
        self.pos = PositionalEncoding(d_model, max_len=max_len)
        self.layers = nn.ModuleList(
            [EncoderBlock(d_model, n_heads, d_ff, dropout=dropout) for _ in range(num_layers)]
        )
        self.head_norm = nn.LayerNorm(d_model * 2)
        self.dropout = nn.Dropout(dropout)
        self.category_head = nn.Linear(d_model * 2, num_categories)
        self.urgency_head = nn.Linear(d_model * 2, num_urgencies)

    def forward(self, input_ids: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        pad_mask = input_ids.eq(self.pad_id)
        x = self.pos(self.embed(input_ids))
        for layer in self.layers:
            x = layer(x, key_padding_mask=pad_mask)
        non_pad = (~pad_mask).unsqueeze(-1)
        mean_pooled = (x * non_pad.float()).sum(dim=1) / non_pad.float().sum(dim=1).clamp(min=1.0)
        masked_for_max = x.masked_fill(~non_pad, -1e9)
        max_pooled = masked_for_max.max(dim=1).values
        pooled = self.dropout(self.head_norm(torch.cat([mean_pooled, max_pooled], dim=-1)))
        return self.category_head(pooled), self.urgency_head(pooled)
