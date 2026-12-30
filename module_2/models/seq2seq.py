"""Custom PyTorch Encoder-Decoder Seq2Seq Transformer for Complaint Summarization."""

from __future__ import annotations

import torch
import torch.nn as nn

from module_2.models.encoder import PositionalEncoding


class HelpdeskSeq2SeqSummarizer(nn.Module):
    """Encoder-Decoder Transformer compressing raw complaints into crisp ticket titles."""

    def __init__(
        self,
        vocab_size: int,
        d_model: int = 96,
        n_heads: int = 4,
        num_encoder_layers: int = 2,
        num_decoder_layers: int = 2,
        d_ff: int = 192,
        max_len: int = 48,
        pad_id: int = 0,
        dropout: float = 0.1,
    ) -> None:
        super().__init__()
        self.pad_id = pad_id
        self.max_len = max_len
        self.embed = nn.Embedding(vocab_size, d_model, padding_idx=pad_id)
        self.pos = PositionalEncoding(d_model, max_len=max_len)
        self.transformer = nn.Transformer(
            d_model=d_model,
            nhead=n_heads,
            num_encoder_layers=num_encoder_layers,
            num_decoder_layers=num_decoder_layers,
            dim_feedforward=d_ff,
            dropout=dropout,
            batch_first=True,
        )
        self.proj = nn.Linear(d_model, vocab_size)

    def forward(self, src_ids: torch.Tensor, tgt_ids: torch.Tensor) -> torch.Tensor:
        src_pad = src_ids.eq(self.pad_id)
        tgt_pad = tgt_ids.eq(self.pad_id)
        tgt_len = tgt_ids.size(1)
        tgt_mask = torch.triu(
            torch.ones(tgt_len, tgt_len, device=tgt_ids.device, dtype=torch.bool),
            diagonal=1,
        )
        src_emb = self.pos(self.embed(src_ids))
        tgt_emb = self.pos(self.embed(tgt_ids))
        out = self.transformer(
            src_emb,
            tgt_emb,
            tgt_mask=tgt_mask,
            src_key_padding_mask=src_pad,
            tgt_key_padding_mask=tgt_pad,
            memory_key_padding_mask=src_pad,
        )
        return self.proj(out)

    @torch.inference_mode()
    def summarize_greedy(
        self,
        src_ids: torch.Tensor,
        *,
        bos_id: int = 2,
        eos_id: int = 3,
        max_len: int = 16,
    ) -> torch.Tensor:
        self.eval()
        ys = torch.tensor([[bos_id]], dtype=torch.long, device=src_ids.device)
        for _ in range(max_len):
            logits = self.forward(src_ids, ys)
            next_id = logits[:, -1, :].argmax(dim=-1, keepdim=True)
            ys = torch.cat([ys, next_id], dim=1)
            if int(next_id[0, 0].item()) == eos_id:
                break
        return ys
