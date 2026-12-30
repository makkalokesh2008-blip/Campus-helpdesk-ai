"""FastAPI Module 2 Service: Custom PyTorch Transformers (Encoder, Decoder, Seq2Seq) on :8002."""

from __future__ import annotations

import json
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import torch
import torch.nn.functional as F
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_2.data.build_dataset import CATEGORIES, URGENCIES
from module_2.models.decoder import HelpdeskDecoderLM
from module_2.models.encoder import HelpdeskEncoderClassifier
from module_2.models.seq2seq import HelpdeskSeq2SeqSummarizer
from module_2.models.tokenizer import VocabTokenizer
from module_2.train_decoder import train_decoder
from module_2.train_encoder import train_encoder
from module_2.train_encoder_decoder import train_seq2seq
from module_2.train_llm_mlm import train_mlm
from module_2.test_llm_mlm import fill_masks
from shared.auth import (
    AuthenticatedUser,
    get_cors_origins,
    get_current_user,
    register_json_error_handlers,
    require_roles,
)

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"


class ClassifyRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {"text": "Water purifier not working in Hostel-A floor 1 pantry"}
        },
    )
    text: str = Field(min_length=3, max_length=2000)


class ClassifyResponse(BaseModel):
    category: str
    urgency: str
    confidence: float
    top3_categories: list[dict[str, float | str]] = Field(default_factory=list)
    probabilities: dict[str, float]
    device: str


class FillMaskRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "masked_text": "The hostel [MASK] curfew starts at 10:30 pm.",
                "top_k": 5,
            }
        },
    )
    masked_text: str = Field(min_length=4, max_length=500)
    top_k: int = Field(default=5, ge=1, le=10)


class DraftRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "prompt": "water_supply :",
                "temperature": 0.7,
                "top_k": 15,
                "top_p": 0.9,
                "max_new_tokens": 24,
            }
        },
    )
    prompt: str = Field(min_length=2, max_length=500)
    temperature: float = Field(default=0.7, ge=0.05, le=2.0)
    top_k: int = Field(default=15, ge=1, le=100)
    top_p: float = Field(default=0.9, ge=0.1, le=1.0)
    max_new_tokens: int = Field(default=24, ge=4, le=64)


class DraftResponse(BaseModel):
    draft: str
    drafted_reply: str
    temperature: float
    top_k: int
    top_p: float
    sampling_config: dict[str, float | int]


class SummarizeRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "complaint_text": "Water purifier RO machine in Hostel-A floor 1 pantry stopped dispensing drinking water since morning."
            }
        },
    )
    complaint_text: str = Field(min_length=4, max_length=2000)


class SummarizeResponse(BaseModel):
    summary: str
    summary_title: str
    input_tokens: int
    output_tokens: int


class _ModelRegistry:
    def __init__(self) -> None:
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.encoder: HelpdeskEncoderClassifier | None = None
        self.enc_tok: VocabTokenizer | None = None
        self.decoder: HelpdeskDecoderLM | None = None
        self.dec_tok: VocabTokenizer | None = None
        self.seq2seq: HelpdeskSeq2SeqSummarizer | None = None
        self.seq_tok: VocabTokenizer | None = None

    def ensure_loaded(self) -> None:
        if not (ARTIFACTS_DIR / "encoder.pt").is_file():
            train_encoder()
        if not (ARTIFACTS_DIR / "decoder.pt").is_file():
            train_decoder()
        if not (ARTIFACTS_DIR / "seq2seq.pt").is_file():
            train_seq2seq()

        if self.encoder is None:
            ckpt = torch.load(ARTIFACTS_DIR / "encoder.pt", map_location=self.device, weights_only=True)
            self.enc_tok = VocabTokenizer.load(ARTIFACTS_DIR / "encoder_vocab.json")
            m = HelpdeskEncoderClassifier(
                vocab_size=ckpt["vocab_size"],
                num_categories=len(CATEGORIES),
                num_urgencies=len(URGENCIES),
                d_model=ckpt.get("d_model", 128),
                n_heads=ckpt.get("n_heads", 4),
                num_layers=ckpt.get("num_layers", 3),
                d_ff=ckpt.get("d_ff", 256),
                max_len=ckpt["max_len"],
                pad_id=self.enc_tok.pad_id,
            ).to(self.device)
            m.load_state_dict(ckpt["state_dict"])
            m.eval()
            self.encoder = m

        if self.decoder is None:
            ckpt = torch.load(ARTIFACTS_DIR / "decoder.pt", map_location=self.device, weights_only=True)
            self.dec_tok = VocabTokenizer.load(ARTIFACTS_DIR / "decoder_vocab.json")
            m = HelpdeskDecoderLM(
                vocab_size=ckpt["vocab_size"],
                d_model=ckpt.get("d_model", 128),
                n_heads=ckpt.get("n_heads", 4),
                num_layers=ckpt.get("num_layers", 3),
                d_ff=ckpt.get("d_ff", 256),
                max_len=ckpt["max_len"],
                pad_id=self.dec_tok.pad_id,
            ).to(self.device)
            m.load_state_dict(ckpt["state_dict"])
            m.eval()
            self.decoder = m

        if self.seq2seq is None:
            ckpt = torch.load(ARTIFACTS_DIR / "seq2seq.pt", map_location=self.device, weights_only=True)
            self.seq_tok = VocabTokenizer.load(ARTIFACTS_DIR / "seq2seq_vocab.json")
            m = HelpdeskSeq2SeqSummarizer(
                vocab_size=ckpt["vocab_size"],
                d_model=ckpt.get("d_model", 128),
                n_heads=ckpt.get("n_heads", 4),
                num_encoder_layers=ckpt.get("num_layers", 3),
                num_decoder_layers=ckpt.get("num_layers", 3),
                d_ff=ckpt.get("d_ff", 256),
                max_len=ckpt["src_len"],
                pad_id=self.seq_tok.pad_id,
            ).to(self.device)
            m.load_state_dict(ckpt["state_dict"])
            m.eval()
            self.seq2seq = m


_registry = _ModelRegistry()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _registry.ensure_loaded()
    yield


app = FastAPI(
    title="Campus Helpdesk Module 2 — Custom PyTorch Transformers",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_origin_regex=r"^https://[a-z0-9\-]+\.trycloudflare\.com$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_json_error_handlers(app)


@app.get("/health", tags=["health"])
@app.get("/api/v1/m2/health", tags=["health"])
async def health() -> dict:
    _registry.ensure_loaded()
    enc_f1 = None
    enc_file = ARTIFACTS_DIR / "encoder_metrics.json"
    if enc_file.is_file():
        enc_f1 = json.loads(enc_file.read_text(encoding="utf-8")).get("test_category_macro_f1")
    mlm_ready = (ARTIFACTS_DIR / "mlm.pt").is_file()
    return {
        "status": "ok",
        "service": "module_2",
        "device": str(_registry.device),
        "encoder_test_f1": enc_f1,
        "mlm_ready": mlm_ready,
        "models_loaded": ["encoder", "mlm", "decoder", "seq2seq"] if mlm_ready else ["encoder", "decoder", "seq2seq"],
    }


@app.post("/api/v1/m2/classify", response_model=ClassifyResponse, tags=["module2"])
@app.post("/api/v1/m2/encoder/predict", response_model=ClassifyResponse, tags=["module2"])
async def classify_complaint(
    payload: ClassifyRequest,
    _user: AuthenticatedUser = Depends(get_current_user),
) -> ClassifyResponse:
    _registry.ensure_loaded()
    assert _registry.encoder is not None and _registry.enc_tok is not None
    ids = torch.tensor(
        [_registry.enc_tok.encode(payload.text, max_len=36)],
        dtype=torch.long,
        device=_registry.device,
    )
    with torch.inference_mode():
        cat_logits, urg_logits = _registry.encoder(ids)
        cat_probs = F.softmax(cat_logits[0], dim=-1)
        urg_probs = F.softmax(urg_logits[0], dim=-1)
        cat_idx = int(cat_probs.argmax().item())
        urg_idx = int(urg_probs.argmax().item())
        probs_map = {CATEGORIES[i]: round(float(cat_probs[i].item()), 4) for i in range(len(CATEGORIES))}
        top3 = [
            {"category": k, "probability": v}
            for k, v in sorted(probs_map.items(), key=lambda kv: kv[1], reverse=True)[:3]
        ]
    return ClassifyResponse(
        category=CATEGORIES[cat_idx],
        urgency=URGENCIES[urg_idx],
        confidence=round(float(cat_probs[cat_idx].item()), 4),
        top3_categories=top3,
        probabilities=probs_map,
        device=str(_registry.device),
    )


@app.post("/api/v1/m2/encoder/fill-mask", tags=["module2"])
async def encoder_fill_mask(
    payload: FillMaskRequest,
    _user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Bidirectional Masked Language Model supporting single AND multiple `[MASK]` tokens."""
    if not (ARTIFACTS_DIR / "mlm.pt").is_file():
        train_mlm()
    return fill_masks(payload.masked_text, top_k=payload.top_k)


@app.post("/api/v1/m2/draft", response_model=DraftResponse, tags=["module2"])
@app.post("/api/v1/m2/decoder/generate", response_model=DraftResponse, tags=["module2"])
async def draft_reply(
    payload: DraftRequest,
    _staff: AuthenticatedUser = Depends(require_roles("warden", "admin")),
) -> DraftResponse:
    _registry.ensure_loaded()
    assert _registry.decoder is not None and _registry.dec_tok is not None
    prompt_ids = torch.tensor(
        [
            _registry.dec_tok.encode(
                payload.prompt, max_len=16, add_bos=True, add_eos=False, pad=False
            )
        ],
        dtype=torch.long,
        device=_registry.device,
    )
    gen = _registry.decoder.generate(
        prompt_ids,
        max_new_tokens=payload.max_new_tokens,
        temperature=payload.temperature,
        top_k=payload.top_k,
        top_p=payload.top_p,
        eos_id=_registry.dec_tok.eos_id,
    )
    decoded = _registry.dec_tok.decode(gen[0].tolist())
    return DraftResponse(
        draft=decoded,
        drafted_reply=decoded,
        temperature=payload.temperature,
        top_k=payload.top_k,
        top_p=payload.top_p,
        sampling_config={
            "temperature": payload.temperature,
            "top_k": payload.top_k,
            "top_p": payload.top_p,
            "max_new_tokens": payload.max_new_tokens,
        },
    )


@app.post("/api/v1/m2/summarize", response_model=SummarizeResponse, tags=["module2"])
@app.post("/api/v1/m2/seq2seq/summarize", response_model=SummarizeResponse, tags=["module2"])
async def summarize_complaint(
    payload: SummarizeRequest,
    _user: AuthenticatedUser = Depends(get_current_user),
) -> SummarizeResponse:
    _registry.ensure_loaded()
    assert _registry.seq2seq is not None and _registry.seq_tok is not None
    raw_tokens = _registry.seq_tok.tokenize(payload.complaint_text)
    src = torch.tensor(
        [_registry.seq_tok.encode(payload.complaint_text, max_len=36)],
        dtype=torch.long,
        device=_registry.device,
    )
    out_ids = _registry.seq2seq.summarize_greedy(
        src, bos_id=_registry.seq_tok.bos_id, eos_id=_registry.seq_tok.eos_id, max_len=14
    )
    summary = _registry.seq_tok.decode(out_ids[0].tolist())
    return SummarizeResponse(
        summary=summary,
        summary_title=summary,
        input_tokens=len(raw_tokens),
        output_tokens=len(_registry.seq_tok.tokenize(summary)),
    )


@app.get("/api/v1/m2/metrics", tags=["module2"])
async def get_metrics(
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> dict:
    _registry.ensure_loaded()
    summary_path = ARTIFACTS_DIR / "m2_summary.json"
    out = (
        json.loads(summary_path.read_text(encoding="utf-8"))
        if summary_path.is_file()
        else {
            "encoder": json.loads((ARTIFACTS_DIR / "encoder_metrics.json").read_text(encoding="utf-8")),
            "decoder": json.loads((ARTIFACTS_DIR / "decoder_samples.json").read_text(encoding="utf-8")),
            "seq2seq": json.loads((ARTIFACTS_DIR / "seq2seq_samples.json").read_text(encoding="utf-8")),
        }
    )
    mlm_file = ARTIFACTS_DIR / "mlm_metrics.json"
    if mlm_file.is_file():
        out["mlm"] = json.loads(mlm_file.read_text(encoding="utf-8"))
    return out


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "module_2.main:app",
        host="0.0.0.0",
        port=int(os.getenv("MODULE2_SERVICE_PORT", "8002")),
        reload=True,
    )
