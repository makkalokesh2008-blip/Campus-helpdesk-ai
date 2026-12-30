"""FastAPI Module 4 Service: Offline Qwen2.5-1.5B (Ollama) + Rule-Awareness Feedback on :8004."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_4.evaluate import (
    ARTIFACTS_DIR,
    DEPARTMENT_BY_CATEGORY,
    _base_zero_shot_baseline,
    evaluate_base_vs_finetuned,
    load_adapter,
    predict_adapter,
    predict_ollama_qwen,
    resolve_recommended_scope,
)
from shared.auth import (
    AuthenticatedUser,
    get_cors_origins,
    get_current_user,
    register_json_error_handlers,
    require_roles,
)
from shared.config import load_root_env

load_root_env()

logger = logging.getLogger("campus_helpdesk.m4")

SLA_BY_URGENCY = {"critical": 2, "high": 8, "medium": 24, "low": 48}


def build_offline_rule_awareness_feedback(text: str, category: str, scope: str) -> str:
    """Return 100% offline rule-awareness guidance tied to official KL University circulars."""
    low = text.lower()
    if any(k in low for k in ("curfew", "1 am", "late", "gate pass", "biometric")):
        return (
            "Rule Awareness (HM-2026-01): Weekday biometric curfew is 10:30 PM (11:30 PM Fri/Sat). "
            "File an online Late-Entry Gate Pass before 9:00 PM for lab/library extensions."
        )
    if category == "mess_food" or any(k in low for k in ("mess", "dal", "chapati", "food", "sick tray", "rebate")):
        return (
            "Rule Awareness (CM-2026-02): All food/dining issues route campus-wide to Central-Mess "
            "(Prof. Meera Iyer). Stale food samples are inspected within 2h; apply sick-tray before "
            "10:30 AM (lunch) or 5:30 PM (dinner)."
        )
    if any(k in low for k in ("spark", "fire", "short circuit", "shock", "smoke")):
        return (
            "Rule Awareness (MT-2026-03 / SEC-2026-05): Live electrical/fire hazards are CRITICAL "
            "(2-hour target SLA). Vacate the immediate socket area and alert Security ext. 2222."
        )
    if category == "water_supply" or "purifier" in low or "ro " in low:
        return (
            "Rule Awareness (MT-2026-03): RO drinking water purifier faults route to Water Works & RO "
            "Maintenance inside your registered hostel block (8-hour target SLA for high urgency)."
        )
    if any(k in low for k in ("shuttle", "bus", "library", "academic", "lab")):
        return (
            "Rule Awareness (LIB-2026-06 / TRP-2026-07): Shared Academic, Library & Transport issues "
            "route to Campus-Common (KL Campus Admin). Shuttles run every 15m; Night Safety Van 10:30 PM-1:30 AM."
        )
    if category == "network" or "wi-fi" in low or "wifi" in low:
        return (
            "Rule Awareness (IT-2026-04): Use Campus-Secure (802.1X). Personal rogue routers are prohibited; "
            "hostel Wi-Fi issues stay inside your own hostel block."
        )
    return (
        f"Rule Awareness (MT-2026-03): Submit hostel room issues strictly under your registered block "
        f"(routed scope: {scope}). SLA targets — Critical 2h, High 8h, Medium 24h, Low 48h."
    )


class RoutePredictRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "text": "Can I stay out until 1 AM on Tuesday? Also stale food in Hostel-A mess.",
                "use_ollama": True,
                "mode": "finetuned",
            }
        },
    )
    text: str = Field(min_length=3, max_length=2000)
    use_ollama: bool = Field(default=True)
    mode: str = Field(default="finetuned", description="'finetuned' or 'base'")


class CompareRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {"text": "RO water purifier stopped dispensing in Hostel-A floor 1 pantry"}
        },
    )
    text: str = Field(min_length=3, max_length=2000)


def _check_ollama_reachable() -> tuple[bool, list[str]]:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    try:
        r = httpx.get(f"{base_url}/api/tags", timeout=1.5)
        if r.status_code == 200:
            return True, [m.get("name", "") for m in r.json().get("models", [])]
    except Exception:
        pass
    return False, []


@asynccontextmanager
async def lifespan(_app: FastAPI):
    load_adapter()
    if not (ARTIFACTS_DIR / "eval_comparison.json").is_file():
        evaluate_base_vs_finetuned(mode="adapter")
    yield


app = FastAPI(
    title="Campus Helpdesk Module 4 — Offline Qwen2.5-1.5B & Rule-Awareness Feedback",
    version="3.0.0",
    description="100% offline campus routing + rule-awareness feedback (Ollama qwen2.5:1.5b + PEFT-ready adapter).",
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
@app.get("/api/v1/m4/health", tags=["health"])
async def health() -> dict:
    load_adapter()
    ollama_ok, models = await asyncio.to_thread(_check_ollama_reachable)
    return {
        "status": "ok",
        "service": "module_4",
        "selected_model": "Qwen/Qwen2.5-1.5B-Instruct",
        "ollama_model": os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b"),
        "ollama_reachable": ollama_ok,
        "ollama_installed_models": models,
        "adapter_loaded": (ARTIFACTS_DIR / "routing_adapter.pkl").is_file(),
        "lora_adapter_present": (ARTIFACTS_DIR / "qwen_lora_adapter").is_dir(),
        "offline_capable": True,
    }


@app.get("/api/v1/m4/status", tags=["module4"])
async def status_info(
    _user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    h = await health()
    return {
        **h,
        "task": "offline rule-awareness feedback + complaint routing",
        "adapter_path": str(ARTIFACTS_DIR / "routing_adapter.pkl"),
    }


@app.post("/api/v1/m4/route", tags=["module4"])
async def route_complaint(
    payload: RoutePredictRequest,
    _user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    use_adapted = payload.mode != "base"
    result: dict | None = None
    if payload.use_ollama:
        result = await asyncio.to_thread(predict_ollama_qwen, payload.text, adapted=use_adapted)

    if result is None:
        if use_adapted:
            result = predict_adapter(payload.text)
            result["rationale"] = (
                f"Classified as '{result['category']}' ({int(result['confidence'] * 100)}% confidence) "
                f"by offline adapter and routed to "
                f"{DEPARTMENT_BY_CATEGORY.get(result['category'], result['department'])} ({result['recommended_scope']})."
            )
        else:
            cat, urg = _base_zero_shot_baseline(payload.text)
            scope = resolve_recommended_scope(payload.text, cat)
            result = {
                "category": cat,
                "department": DEPARTMENT_BY_CATEGORY.get(cat, "Campus Helpdesk Triage Desk"),
                "urgency": urg,
                "recommended_scope": scope,
                "confidence": 0.5,
                "latency_ms": 0.1,
                "model_used": "base_zero_shot_fallback",
                "model_id": "Zero-Shot Keyword Baseline",
                "rationale": f"Zero-shot baseline matched '{cat}'.",
            }

    urg = result.get("urgency", "medium")
    result["sla_hours"] = SLA_BY_URGENCY.get(urg, 24)
    result["rule_awareness_feedback"] = build_offline_rule_awareness_feedback(
        payload.text, result["category"], result["recommended_scope"]
    )
    result["offline_capable"] = True
    return result


@app.post("/api/v1/m4/compare", tags=["module4"])
async def compare_base_vs_finetuned(
    payload: CompareRequest,
    _user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    """Live side-by-side comparison of Base zero-shot vs Adapted offline routing + rule feedback."""
    base_res = await asyncio.to_thread(predict_ollama_qwen, payload.text, adapted=False)
    ft_res = await asyncio.to_thread(predict_ollama_qwen, payload.text, adapted=True)
    if base_res is None:
        b_cat, b_urg = _base_zero_shot_baseline(payload.text)
        base_res = {
            "category": b_cat,
            "urgency": b_urg,
            "recommended_scope": resolve_recommended_scope(payload.text, b_cat),
            "model_used": "base_zero_shot_fallback",
            "latency_ms": 0.1,
        }
    if ft_res is None:
        ft_res = predict_adapter(payload.text)

    ft_res["sla_hours"] = SLA_BY_URGENCY.get(ft_res.get("urgency", "medium"), 24)
    ft_res["rule_awareness_feedback"] = build_offline_rule_awareness_feedback(
        payload.text, ft_res["category"], ft_res["recommended_scope"]
    )
    return {
        "input": payload.text,
        "base": base_res,
        "finetuned": ft_res,
    }


@app.get("/api/v1/m4/eval", tags=["module4"])
async def get_eval_report(
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> dict:
    eval_file = ARTIFACTS_DIR / "eval_comparison.json"
    if eval_file.is_file():
        return json.loads(eval_file.read_text(encoding="utf-8"))
    return evaluate_base_vs_finetuned(mode="adapter")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "module_4.main:app",
        host="0.0.0.0",
        port=int(os.getenv("MODULE4_SERVICE_PORT", "8004")),
        reload=True,
    )
