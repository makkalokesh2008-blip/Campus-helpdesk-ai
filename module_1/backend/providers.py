"""Resilient multimodal provider layer for Module 1.

Uses the official `google-genai` SDK (`gemini-3.5-flash-lite` + dynamic working model
discovery) with structured error tracking (never silently swallowing key/quota errors!),
optional local Ollama vision/LLM, and honest offline metadata fallbacks.
"""

from __future__ import annotations

import asyncio
import base64
import io
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import httpx
from PIL import ExifTags, Image, ImageStat

from module_1.backend.db import list_circulars
from module_1.backend.routing import classify_domain_text
from module_1.backend.schemas import (
    ConfidenceLevel,
    ImageComplaintResponse,
    SeverityLevel,
    TextAnswerResponse,
    VideoMCQItem,
    VideoRulesResponse,
)
from module_jwt.security import load_root_env

load_root_env()

logger = logging.getLogger("campus_helpdesk.m1.providers")

_last_provider_error: str | None = None
_verified_gemini_model: str | None = None


def get_last_provider_error() -> str | None:
    return _last_provider_error


def _sanitize_error(exc: Exception) -> str:
    msg = f"{type(exc).__name__}: {str(exc)}"
    # Strip any accidental secret/key patterns
    msg = re.sub(r"(AIza|AQ\.)[A-Za-z0-9_\-\.]+", "[REDACTED_KEY]", msg)
    return msg[:260]


def get_provider_mode_config() -> str:
    return os.getenv("PROVIDER_MODE", "auto").strip().lower()


def _should_try_external(provider: str) -> bool:
    mode = get_provider_mode_config()
    if mode == "heuristic":
        return False
    if mode == "auto":
        return True
    return mode == provider


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def _match_circulars(question: str, top_k: int = 2) -> list[dict[str, Any]]:
    circulars = [c.model_dump() for c in list_circulars()]
    q_tokens = _tokenize(question)
    scored: list[tuple[int, dict[str, Any]]] = []
    for doc in circulars:
        keywords = set(k.lower() for k in doc.get("keywords", []))
        title_tokens = _tokenize(doc.get("title", ""))
        body_tokens = _tokenize(doc.get("content", ""))
        score = (
            len(q_tokens & keywords) * 6
            + len(q_tokens & title_tokens) * 3
            + len(q_tokens & body_tokens)
        )
        scored.append((score, doc))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    if scored and scored[0][0] > 0:
        return [doc for score, doc in scored[:top_k] if score > 0]
    return [circulars[0]] if circulars else []


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start : end + 1]
    return json.loads(cleaned)


def _resolve_gemini_model_candidates() -> list[str]:
    configured = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    candidates = [configured] if configured else []
    for fallback in (
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-lite",
        "gemini-3-flash",
    ):
        if fallback not in candidates:
            candidates.append(fallback)
    if _verified_gemini_model and _verified_gemini_model in candidates:
        candidates.remove(_verified_gemini_model)
        candidates.insert(0, _verified_gemini_model)
    return candidates


def _sync_gemini_call(
    *,
    api_key: str,
    prompt: str,
    mime_type: str | None = None,
    file_bytes: bytes | None = None,
    extra_parts: list[tuple[bytes, str]] | None = None,
) -> dict[str, Any]:
    global _verified_gemini_model
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    contents: list[Any] = [prompt]
    if file_bytes and mime_type and len(file_bytes) <= 15 * 1024 * 1024:
        contents.append(types.Part.from_bytes(data=file_bytes, mime_type=mime_type))
    if extra_parts:
        for p_bytes, p_mime in extra_parts:
            contents.append(types.Part.from_bytes(data=p_bytes, mime_type=p_mime))

    last_exc: Exception | None = None
    for model_name in _resolve_gemini_model_candidates():
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )
            _verified_gemini_model = model_name
            return _extract_json_object(response.text or "{}")
        except Exception as exc:
            last_exc = exc
            err_str = str(exc)
            # Retry next candidate model on 404/NOT_FOUND or transient 503/UNAVAILABLE spikes
            if (
                "404" in err_str
                or "NOT_FOUND" in err_str
                or "no longer available" in err_str
                or "503" in err_str
                or "UNAVAILABLE" in err_str
            ):
                logger.warning("Gemini model %s unavailable (%s); trying next candidate", model_name, err_str[:120])
                continue
            raise
    assert last_exc is not None
    raise last_exc


async def _call_gemini_json(
    *,
    prompt: str,
    mime_type: str | None = None,
    file_bytes: bytes | None = None,
    extra_parts: list[tuple[bytes, str]] | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    global _last_provider_error
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None, "GEMINI_API_KEY not configured"
    try:
        res = await asyncio.wait_for(
            asyncio.to_thread(
                _sync_gemini_call,
                api_key=api_key,
                prompt=prompt,
                mime_type=mime_type,
                file_bytes=file_bytes,
                extra_parts=extra_parts,
            ),
            timeout=25.0,
        )
        _last_provider_error = None
        return res, None
    except Exception as exc:
        sanitized = _sanitize_error(exc)
        _last_provider_error = sanitized
        logger.warning("Gemini multimodal call failed: %s", sanitized)
        return None, sanitized


async def _call_ollama_json(
    prompt: str,
    *,
    image_b64: str | None = None,
    vision: bool = False,
) -> dict[str, Any] | None:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").strip()
    if not base_url:
        return None
    model = (
        os.getenv("OLLAMA_VISION_MODEL", "llava").strip()
        if vision
        else os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b").strip()
    )
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            if vision:
                # Confirm the vision model is actually pulled locally before invoking
                tags = await client.get(f"{base_url.rstrip('/')}/api/tags")
                tags.raise_for_status()
                installed = {m.get("name", "").split(":")[0] for m in tags.json().get("models", [])}
                if model.split(":")[0] not in installed:
                    return None

            body: dict[str, Any] = {
                "model": model,
                "prompt": prompt,
                "format": "json",
                "stream": False,
            }
            if image_b64:
                body["images"] = [image_b64]
            resp = await client.post(f"{base_url.rstrip('/')}/api/generate", json=body)
            resp.raise_for_status()
            return _extract_json_object(resp.json().get("response", ""))
    except Exception as exc:
        logger.debug("Ollama call skipped/failed: %s", exc)
        return None


def _try_local_whisper(file_bytes: bytes, filename: str) -> str | None:
    enabled = os.getenv("ENABLE_LOCAL_WHISPER", "false").lower() in ("1", "true", "yes")
    if not enabled and get_provider_mode_config() != "local_whisper":
        return None
    model_size = os.getenv("WHISPER_MODEL_SIZE", "base")
    suffix = Path(filename).suffix or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=True) as tmp:
        tmp.write(file_bytes)
        tmp.flush()
        try:
            from faster_whisper import WhisperModel  # type: ignore

            model = WhisperModel(model_size, device="cpu", compute_type="int8")
            segments, _info = model.transcribe(tmp.name)
            text = " ".join(seg.text.strip() for seg in segments).strip()
            return text or None
        except Exception:
            pass
        try:
            import whisper  # type: ignore

            model = whisper.load_model(model_size)
            res = model.transcribe(tmp.name)
            text = str(res.get("text", "")).strip()
            return text or None
        except Exception:
            return None


# ---------------------------------------------------------------------------
# 1. Text Circular Q&A + Typed Complaint Analysis
# ---------------------------------------------------------------------------
async def answer_campus_question(question: str) -> tuple[TextAnswerResponse, str]:
    matched = _match_circulars(question, top_k=2)
    if not matched:
        return (
            TextAnswerResponse(
                answer="No campus circulars are currently loaded. Contact the Campus Helpdesk.",
                source="Campus Helpdesk Registry",
            ),
            "fallback_offline",
        )

    context_block = "\n\n".join(
        f"[{doc['source']}]\n{doc['title']}\n{doc['content']}" for doc in matched
    )
    prompt = (
        "You are the KL University Campus Helpdesk AI. Answer the student's question accurately using ONLY "
        "the official campus circulars below. Return JSON with exact keys: "
        '{"answer": "...", "source": "..."}.\n\n'
        f"CIRCULARS:\n{context_block}\n\nQUESTION: {question}"
    )

    if _should_try_external("gemini"):
        data, _err = await _call_gemini_json(prompt=prompt)
        if data and "answer" in data and "source" in data:
            return TextAnswerResponse(answer=str(data["answer"]), source=str(data["source"])), "gemini"

    if _should_try_external("ollama"):
        data = await _call_ollama_json(prompt)
        if data and "answer" in data and "source" in data:
            return TextAnswerResponse(answer=str(data["answer"]), source=str(data["source"])), "ollama"

    primary = matched[0]
    return (
        TextAnswerResponse(
            answer=f"{primary['title']}: {primary['content']}",
            source=primary["source"],
        ),
        "circular_lookup",
    )


async def analyze_text_complaint(complaint_text: str) -> tuple[dict[str, Any], str, str | None]:
    valid_categories = "mess_food|water_supply|plumbing|electrical|sanitation|security|network|carpentry|general_inquiry"
    prompt = (
        "Classify this student campus/hostel complaint into JSON with exact keys: "
        f'{{"category": "{valid_categories}", "urgency": "low|medium|high|critical", '
        '"summary": "one crisp sentence"}}.\n'
        "Use 'water_supply' for RO water purifier or drinking water issues, 'mess_food' for dining/mess food, "
        "'carpentry' ONLY for wooden furniture/doors/locks.\n\n"
        f"COMPLAINT: {complaint_text}"
    )
    err_reason: str | None = None
    if _should_try_external("gemini"):
        data, err_reason = await _call_gemini_json(prompt=prompt)
        if data and "category" in data and "urgency" in data:
            urg = str(data["urgency"]).lower()
            if urg not in ("low", "medium", "high", "critical"):
                urg = "medium"
            return {
                "category": str(data["category"]),
                "urgency": urg,
                "summary": str(data.get("summary", complaint_text[:220])),
                "confidence": "high",
                "needs_review": False,
            }, "gemini", None

    cat, _dept, urg, _title, matched = classify_domain_text(complaint_text)
    return {
        "category": cat,
        "urgency": urg,
        "summary": complaint_text[:240],
        "confidence": "high" if matched else "medium",
        "needs_review": not matched,
    }, "local_classifier", err_reason


# ---------------------------------------------------------------------------
# 2. Audio Complaint Triage Provider
# ---------------------------------------------------------------------------
def inspect_audio_metadata(file_bytes: bytes, filename: str, mime_type: str) -> dict[str, Any]:
    ext = Path(filename).suffix.lower().lstrip(".") or "bin"
    meta: dict[str, Any] = {
        "filename": Path(filename).name,
        "mime_type": mime_type,
        "container": ext.upper(),
        "bytes": len(file_bytes),
        "duration_sec": None,
        "sample_rate_hz": None,
        "channels": None,
        "is_silent_wav": False,
    }
    try:
        with wave.open(io.BytesIO(file_bytes), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            channels = wf.getnchannels()
            meta["container"] = "WAV/PCM"
            meta["sample_rate_hz"] = rate
            meta["channels"] = channels
            if rate > 0:
                meta["duration_sec"] = round(frames / float(rate), 2)
            raw_pcm = wf.readframes(min(frames, rate * 2))
            if raw_pcm and max(raw_pcm) == 0 and min(raw_pcm) == 0:
                meta["is_silent_wav"] = True
            return meta
    except Exception:
        pass

    if file_bytes.startswith(b"ID3") or file_bytes[:2] == b"\xff\xfb":
        meta["container"] = "MP3"
    elif file_bytes.startswith(b"OggS"):
        meta["container"] = "OGG"
    elif file_bytes.startswith(b"fLaC"):
        meta["container"] = "FLAC"
    elif file_bytes.startswith(b"\x1a\x45\xdf\xa3"):
        meta["container"] = "WEBM"
    elif b"ftyp" in file_bytes[:64]:
        meta["container"] = "M4A/MP4"
    return meta


async def analyze_audio_complaint(
    *,
    file_bytes: bytes,
    filename: str,
    mime_type: str,
    hostel_block: str | None,
    transcript_hint: str | None = None,
) -> tuple[dict[str, Any], str]:
    audio_meta = inspect_audio_metadata(file_bytes, filename, mime_type)
    hint_clean = (transcript_hint or "").strip()
    valid_categories = "mess_food|water_supply|plumbing|electrical|sanitation|security|network|carpentry|general_inquiry"
    err_reason: str | None = None

    # Only send non-silent audio to Gemini ASR; if user already captured Web Speech text or silent test WAV, handle honestly
    if _should_try_external("gemini") and not audio_meta.get("is_silent_wav"):
        prompt = (
            "Listen carefully to this student voice complaint audio and return JSON with exact keys: "
            f'{{"transcript": "...", "category": "{valid_categories}", "urgency": "low|medium|high|critical", "summary": "..."}}.\n'
            "CRITICAL RULES: "
            "1. If the audio is silent, noise-only, or contains no intelligible speech, set transcript='[No intelligible speech detected in audio]' and category='general_inquiry'. "
            "2. NEVER invent 'carpentry' unless wooden furniture, door locks, or windows are explicitly mentioned. "
            "3. Use 'mess_food' for mess/food/dining, 'water_supply' for RO/water purifiers. "
            f"Optional transcript_hint: {hint_clean or 'none'}."
        )
        data, err_reason = await _call_gemini_json(
            prompt=prompt, mime_type=mime_type, file_bytes=file_bytes
        )
        if data and {"transcript", "category", "urgency"}.issubset(data):
            transcript_val = str(data["transcript"]).strip()
            if hint_clean and ("no intelligible speech" in transcript_val.lower() or len(transcript_val) < 4):
                transcript_val = hint_clean
            cat_val = str(data["category"])
            urg_val = str(data["urgency"]).lower()
            if urg_val not in ("low", "medium", "high", "critical"):
                urg_val = "medium"
            return {
                "transcript": transcript_val,
                "category": cat_val,
                "urgency": urg_val,
                "summary": str(data.get("summary", transcript_val[:220])),
                "confidence": "high" if "no intelligible speech" not in transcript_val.lower() else "low",
                "needs_review": "no intelligible speech" in transcript_val.lower(),
                "media_metadata": audio_meta,
                "provider_error": None,
            }, "gemini"

    # Try local Whisper if enabled
    if get_provider_mode_config() in ("auto", "local_whisper"):
        local_text = _try_local_whisper(file_bytes, filename)
        if local_text:
            cat, _dept, urg, _title, matched = classify_domain_text(local_text)
            return {
                "transcript": local_text,
                "category": cat,
                "urgency": urg,
                "summary": local_text[:220],
                "confidence": "high" if matched else "medium",
                "needs_review": not matched,
                "media_metadata": audio_meta,
                "provider_error": err_reason,
            }, "local_whisper"

    dur_str = (
        f"{audio_meta['duration_sec']}s"
        if audio_meta.get("duration_sec") is not None
        else f"{audio_meta['bytes']} bytes"
    )

    if hint_clean:
        cat, _dept, urg, _title, matched = classify_domain_text(hint_clean)
        return {
            "transcript": hint_clean,
            "category": cat,
            "urgency": urg,
            "summary": hint_clean[:220],
            "confidence": "medium" if matched else "low",
            "needs_review": not matched,
            "media_metadata": audio_meta,
            "provider_error": err_reason,
        }, "speech_hint"

    # Honest offline fallback: never hallucinate fake complaints or carpentry
    stem_text = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    cat, _dept, urg, _title, matched = classify_domain_text(stem_text)
    reason_note = f" ({err_reason})" if err_reason else ""
    transcript_out = (
        f"[Audio uploaded: {audio_meta['container']}, {dur_str} — speech-to-text unavailable{reason_note}; "
        "flagged for manual review.]"
    )
    return {
        "transcript": transcript_out,
        "category": cat if matched else "general_inquiry",
        "urgency": urg if matched else "medium",
        "summary": f"Audio complaint ({audio_meta['container']}, {dur_str}) awaiting transcription/review.",
        "confidence": "low",
        "needs_review": True,
        "media_metadata": audio_meta,
        "provider_error": err_reason,
    }, "fallback_offline"


# ---------------------------------------------------------------------------
# 3. Video Complaint Analysis (for Report a Problem) + Rules Quiz (for /m1/video)
# ---------------------------------------------------------------------------
def _probe_video_metadata(file_bytes: bytes, filename: str) -> dict[str, Any]:
    ext = Path(filename).suffix.lower() or ".mp4"
    size_kb = round(len(file_bytes) / 1024, 1)
    container = (
        "MP4/ISO-BMFF"
        if b"ftyp" in file_bytes[:64]
        else ("WebM/EBML" if file_bytes.startswith(b"\x1a\x45\xdf\xa3") else ext.upper().lstrip("."))
    )
    return {"container": container, "size_kb": size_kb, "filename": Path(filename).name}


def _extract_video_keyframe(file_bytes: bytes, filename: str) -> bytes | None:
    """Extract 1 JPEG keyframe via cv2 (OpenCV) or ffmpeg if installed on host."""
    suffix = Path(filename).suffix or ".mp4"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        in_path = Path(td) / f"in{suffix}"
        out_path = Path(td) / "frame.png"
        in_path.write_bytes(file_bytes)
        try:
            import cv2  # type: ignore

            cap = cv2.VideoCapture(str(in_path))
            if cap.isOpened():
                total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
                if total > 4:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, min(total // 3, 24))
                ok, frame = cap.read()
                cap.release()
                if ok and frame is not None:
                    ok_enc, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
                    if ok_enc:
                        return bytes(buf)
        except Exception:
            pass
        if shutil.which("ffmpeg"):
            try:
                subprocess.run(
                    ["ffmpeg", "-y", "-i", str(in_path), "-frames:v", "1", str(out_path)],
                    capture_output=True,
                    timeout=5.0,
                )
                if out_path.is_file() and out_path.stat().st_size > 0:
                    return out_path.read_bytes()
            except Exception:
                pass
    return None


async def analyze_video_complaint(
    *,
    file_bytes: bytes,
    filename: str,
    mime_type: str,
    context_note: str | None = None,
) -> tuple[dict[str, Any], str]:
    """Analyze a student complaint video (NO MCQs!) into issue_type, category, urgency, summary."""
    meta = _probe_video_metadata(file_bytes, filename)
    note_clean = (context_note or "").strip()
    valid_categories = "mess_food|water_supply|plumbing|electrical|sanitation|security|network|carpentry|general_inquiry"
    err_reason: str | None = None

    if _should_try_external("gemini"):
        prompt = (
            "Inspect this campus/hostel complaint video and return JSON with exact keys: "
            f'{{"issue_type": "...", "category": "{valid_categories}", "urgency": "low|medium|high|critical", '
            '"location_hint": "...", "summary": "concise 1-2 sentence description"}}.\n'
            f"Optional user context note: {note_clean or 'none'}."
        )
        data, err_reason = await _call_gemini_json(
            prompt=prompt, mime_type=mime_type, file_bytes=file_bytes
        )
        if data and {"summary", "category", "urgency"}.issubset(data):
            urg = str(data["urgency"]).lower()
            if urg not in ("low", "medium", "high", "critical"):
                urg = "medium"
            return {
                "issue_type": str(data.get("issue_type", "Video complaint report")),
                "category": str(data["category"]),
                "urgency": urg,
                "location_hint": str(data.get("location_hint", "")),
                "summary": str(data["summary"]),
                "confidence": "high",
                "needs_review": False,
                "media_metadata": meta,
                "provider_error": None,
            }, "gemini"

    # Try Ollama vision on an extracted keyframe if available
    frame_bytes = _extract_video_keyframe(file_bytes, filename)
    if frame_bytes and _should_try_external("ollama"):
        b64 = base64.b64encode(frame_bytes).decode("ascii")
        data = await _call_ollama_json(
            f"Describe the campus maintenance issue in this frame in JSON: {{\"issue_type\": \"...\", \"category\": \"{valid_categories}\", \"urgency\": \"low|medium|high|critical\", \"summary\": \"...\"}}.",
            image_b64=b64,
            vision=True,
        )
        if data and {"summary", "category", "urgency"}.issubset(data):
            urg = str(data["urgency"]).lower()
            if urg not in ("low", "medium", "high", "critical"):
                urg = "medium"
            return {
                "issue_type": str(data.get("issue_type", "Video frame analysis")),
                "category": str(data["category"]),
                "urgency": urg,
                "location_hint": "",
                "summary": str(data["summary"]),
                "confidence": "medium",
                "needs_review": False,
                "media_metadata": meta,
                "provider_error": err_reason,
            }, "ollama_vision"

    combined = f"{note_clean} {Path(filename).stem.replace('_', ' ').replace('-', ' ')}".strip()
    cat, _dept, urg, title, matched = classify_domain_text(combined)
    if note_clean:
        return {
            "issue_type": title,
            "category": cat,
            "urgency": urg,
            "location_hint": "",
            "summary": note_clean[:240],
            "confidence": "medium" if matched else "low",
            "needs_review": not matched,
            "media_metadata": meta,
            "provider_error": err_reason,
        }, "context_note"

    return {
        "issue_type": "Video complaint uploaded (vision inspection unavailable)",
        "category": cat if matched else "general_inquiry",
        "urgency": urg if matched else "medium",
        "location_hint": "",
        "summary": f"Video clip '{meta['filename']}' ({meta['container']}, {meta['size_kb']} KB) uploaded; requires manual review.",
        "confidence": "low",
        "needs_review": True,
        "media_metadata": meta,
        "provider_error": err_reason,
    }, "fallback_offline"


async def analyze_rules_video(
    *,
    file_bytes: bytes,
    filename: str,
    mime_type: str,
    context_note: str | None = None,
) -> tuple[VideoRulesResponse, str]:
    """Orientation / Policy Briefing Quiz generator (`POST /api/v1/m1/video` rubric schema)."""
    circulars = [c.model_dump() for c in list_circulars()]
    note_clause = f" User context note: {context_note.strip()}." if context_note and context_note.strip() else ""
    prompt = (
        "Summarize this campus-rules orientation video and generate 3 to 5 multiple-choice verification questions "
        "grounded in campus rules. Return JSON with exact keys: "
        '{"summary": "...", "mcqs": [{"question": "...", "options": ["A", "B", "C", "D"], "answer": "exact option string"}]}.'
        f"{note_clause}"
    )

    if _should_try_external("gemini"):
        data, _err = await _call_gemini_json(
            prompt=prompt, mime_type=mime_type, file_bytes=file_bytes
        )
        if data and "summary" in data and isinstance(data.get("mcqs"), list) and data["mcqs"]:
            try:
                parsed = VideoRulesResponse(
                    summary=str(data["summary"]),
                    mcqs=[VideoMCQItem(**item) for item in data["mcqs"]],
                )
                return parsed, "gemini"
            except Exception as exc:
                logger.warning("Gemini video quiz schema mismatch: %s", exc)

    meta = _probe_video_metadata(file_bytes, filename)
    signal_lower = f"{filename} {context_note or ''}".lower()

    if any(k in signal_lower for k in ("mess", "dining", "food", "hygiene")):
        doc = next((c for c in circulars if c["category"] == "mess_food"), circulars[0])
        mcqs = [
            VideoMCQItem(
                question="What are the weekday Central Mess breakfast hours?",
                options=["6:00 AM–8:00 AM", "7:30 AM–9:30 AM", "8:30 AM–10:30 AM", "7:00 AM–9:00 AM"],
                answer="7:30 AM–9:30 AM",
            ),
            VideoMCQItem(
                question="Within how many hours must food quality or stale meal complaints undergo sample inspection?",
                options=["2 hours", "6 hours", "12 hours", "24 hours"],
                answer="2 hours",
            ),
            VideoMCQItem(
                question="What minimum approved leave duration qualifies for a mess fee rebate?",
                options=["2 consecutive days", "4 consecutive days", "7 consecutive days", "10 consecutive days"],
                answer="4 consecutive days",
            ),
        ]
    else:
        doc = circulars[0]
        mcqs = [
            VideoMCQItem(
                question="What is the standard weekday hostel biometric in-time for undergraduate blocks?",
                options=["9:30 PM", "10:30 PM", "11:30 PM", "12:00 AM"],
                answer="10:30 PM",
            ),
            VideoMCQItem(
                question="By what time should an online Late-Entry Gate Pass be submitted for academic lab work?",
                options=["Before 6:00 PM", "Before 9:00 PM", "Before 10:30 PM", "After midnight"],
                answer="Before 9:00 PM",
            ),
            VideoMCQItem(
                question="During which hours are daily hostel quiet hours enforced?",
                options=["9:00 PM to 5:00 AM", "10:00 PM to 6:00 AM", "11:00 PM to 6:00 AM", "12:00 AM to 7:00 AM"],
                answer="11:00 PM to 6:00 AM",
            ),
        ]

    summary = (
        f"Orientation briefing '{meta['filename']}' ({meta['container']}, {meta['size_kb']} KB). "
        f"Policy focus: {doc['title']} ({doc['source']}). {doc['content']}"
    )
    return VideoRulesResponse(summary=summary, mcqs=mcqs), "circular_lookup"


# ---------------------------------------------------------------------------
# 4. Image Complaint Triage Provider (Real Gemini Vision -> Ollama -> Honest Fallback)
# ---------------------------------------------------------------------------
def inspect_image_metadata(file_bytes: bytes) -> dict[str, Any]:
    info: dict[str, Any] = {
        "width": 0,
        "height": 0,
        "format": "UNKNOWN",
        "mean_r": 120.0,
        "mean_g": 120.0,
        "mean_b": 120.0,
        "brightness": 120.0,
        "exif": {},
    }
    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            info["width"] = img.width
            info["height"] = img.height
            info["format"] = img.format or "IMAGE"
            raw_exif = img.getexif()
            if raw_exif:
                exif_clean: dict[str, str] = {}
                for tag_id, val in raw_exif.items():
                    tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                    if tag_name in ("Make", "Model", "DateTime", "Software"):
                        exif_clean[tag_name] = str(val)[:64]
                info["exif"] = exif_clean
            rgb = img.convert("RGB")
            stat = ImageStat.Stat(rgb)
            r, g, b = stat.mean
            info["mean_r"] = round(r, 1)
            info["mean_g"] = round(g, 1)
            info["mean_b"] = round(b, 1)
            info["brightness"] = round(0.299 * r + 0.587 * g + 0.114 * b, 1)
    except Exception:
        pass
    return info


async def analyze_complaint_image(
    *,
    file_bytes: bytes,
    filename: str,
    mime_type: str,
    hostel_block: str | None = None,
    description_hint: str | None = None,
) -> tuple[ImageComplaintResponse, str, dict[str, Any]]:
    """Analyze a complaint photo. Returns (schema_response, provider_used, extra_metadata)."""
    block = hostel_block or "Hostel-B"
    hint_clean = (description_hint or "").strip()
    err_reason: str | None = None

    prompt = (
        "Carefully inspect the pixels of this campus/hostel complaint photo and return JSON with exact keys: "
        '{"issue_type": "...", "location_hint": "...", "severity": "low|medium|high|critical", '
        '"category": "mess_food|water_supply|plumbing|electrical|sanitation|security|network|carpentry|general_inquiry", '
        '"visual_summary": "concise description of what is literally visible in the image"}.\n'
        "CRITICAL RULES: "
        "1. Describe ONLY what you actually see (e.g., ceiling fan burning/fire, leaking pipe, dirty mess food tray, broken switch). "
        "2. If fire, flames, sparks, or smoke are visible, set severity='critical'. "
        "3. Do NOT guess 'corridor distribution panel' if a ceiling fan or other object is shown. "
        f"Known location context: {block}. Optional user description: {hint_clean or 'none'}."
    )

    if _should_try_external("gemini"):
        data, err_reason = await _call_gemini_json(
            prompt=prompt, mime_type=mime_type, file_bytes=file_bytes
        )
        if data and {"issue_type", "location_hint", "severity"}.issubset(data):
            sev = str(data["severity"]).lower()
            if sev not in ("low", "medium", "high", "critical"):
                sev = "medium"
            return (
                ImageComplaintResponse(
                    issue_type=str(data["issue_type"]),
                    location_hint=str(data["location_hint"]),
                    severity=sev,
                ),
                "gemini",
                {
                    "category": str(data.get("category", "")),
                    "visual_summary": str(data.get("visual_summary", data["issue_type"])),
                    "needs_review": False,
                    "provider_error": None,
                },
            )

    if _should_try_external("ollama"):
        img_b64 = base64.b64encode(file_bytes).decode("ascii")
        data = await _call_ollama_json(prompt, image_b64=img_b64, vision=True)
        if data and {"issue_type", "location_hint", "severity"}.issubset(data):
            sev = str(data["severity"]).lower()
            if sev not in ("low", "medium", "high", "critical"):
                sev = "medium"
            return (
                ImageComplaintResponse(
                    issue_type=str(data["issue_type"]),
                    location_hint=str(data["location_hint"]),
                    severity=sev,
                ),
                "ollama_vision",
                {
                    "category": str(data.get("category", "")),
                    "visual_summary": str(data.get("visual_summary", data["issue_type"])),
                    "needs_review": False,
                    "provider_error": err_reason,
                },
            )

    # Honest offline fallback — NEVER hallucinate "corridor distribution panel" from filename!
    signals = inspect_image_metadata(file_bytes)
    dim_tag = f"{signals['width']}x{signals['height']} {signals['format']}"

    if hint_clean:
        cat, _dept, sev, title, matched = classify_domain_text(hint_clean)
        return (
            ImageComplaintResponse(
                issue_type=title if matched else f"Visual report: {hint_clean[:80]}",
                location_hint=f"{block} ({dim_tag}) — based on user note",
                severity=sev,
            ),
            "description_hint",
            {
                "category": cat,
                "visual_summary": hint_clean,
                "needs_review": not matched,
                "provider_error": err_reason,
            },
        )

    stem_clean = Path(filename).stem.replace("_", " ").replace("-", " ").strip()
    cat, _dept, sev, title, matched = classify_domain_text(stem_clean)
    reason_suffix = f" ({err_reason})" if err_reason else ""

    if matched:
        return (
            ImageComplaintResponse(
                issue_type=f"{title} (offline unverified photo)",
                location_hint=f"{block} ({dim_tag}) — Vision AI unavailable{reason_suffix}",
                severity=sev,
            ),
            "fallback_offline",
            {
                "category": cat,
                "visual_summary": f"Photo {dim_tag}; Vision AI unavailable{reason_suffix}.",
                "needs_review": True,
                "provider_error": err_reason,
            },
        )

    return (
        ImageComplaintResponse(
            issue_type="Uploaded photo awaiting visual review (Vision AI unavailable)",
            location_hint=f"{block} ({dim_tag}) — please add a short description or enable Vision AI",
            severity="medium",
        ),
        "fallback_offline",
        {
            "category": "general_inquiry",
            "visual_summary": f"Photo {dim_tag}; Vision AI unavailable{reason_suffix}.",
            "needs_review": True,
            "provider_error": err_reason,
        },
    )
