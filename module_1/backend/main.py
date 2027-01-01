"""FastAPI Module 1 Multimodal Intake, Smart Routing, Ticketing & Governance (Port 8001)."""

from __future__ import annotations

import base64
import csv
import io
import os
import sys
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from PIL import Image

_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from module_1.backend.db import (
    append_ticket_event,
    cancel_open_ticket,
    confirm_close_ticket,
    create_ticket,
    delete_circular,
    get_dashboard_summary_for_user,
    get_notifications_for_user,
    get_ticket,
    get_upload_dir,
    init_m1_db,
    list_circulars,
    list_ticket_events,
    list_tickets_for_user,
    transfer_ticket_scope,
    update_ticket,
    upsert_circular,
)
from module_1.backend.providers import (
    _extract_video_keyframe,
    analyze_audio_complaint,
    analyze_complaint_image,
    analyze_rules_video,
    analyze_text_complaint,
    analyze_video_complaint,
    answer_campus_question,
    get_last_provider_error,
    get_provider_mode_config,
)
from module_1.backend.routing import (
    assert_student_can_select_scope,
    preview_ticket_routing,
    resolve_ticket_routing,
)
from module_1.backend.schemas import (
    AudioComplaintResponse,
    AudioTicketPayload,
    CircularItem,
    ImageComplaintResponse,
    Module1HealthResponse,
    PreviewRouteRequest,
    PreviewRouteResponse,
    TextAnswerResponse,
    TextComplaintRequest,
    TextQuestionRequest,
    TicketAssignRequest,
    TicketCancelRequest,
    TicketCommentRequest,
    TicketConfirmCloseRequest,
    TicketEscalateRequest,
    TicketEventRecord,
    TicketListResponse,
    TicketRecord,
    TicketReopenRequest,
    TicketResolveRequest,
    TicketStatusUpdateRequest,
    TicketTransferRequest,
    VideoRulesResponse,
)
from module_jwt.db import (
    create_user,
    get_mongo_db,
    get_storage_backend,
    get_user_by_email,
    get_user_by_id,
    list_all_users,
    list_allowlist,
    remove_allowlist_entry,
    set_user_active,
    update_user_hostel_block,
    upsert_allowlist_entry,
)
from module_jwt.schemas import (
    AdminProvisionWardenRequest,
    AdminUserActiveRequest,
    AdminUserHostelRequest,
    AllowlistEntry,
    AllowlistUpsertRequest,
    UserPublic,
)
from shared.auth import (
    AuthenticatedUser,
    ensure_ticket_access,
    get_cors_origins,
    get_current_user,
    register_json_error_handlers,
    require_roles,
)

MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "30")) * 1024 * 1024
_FORBIDDEN_UPLOAD_EXTS = {".exe", ".php", ".sh", ".bat", ".js", ".svg", ".html", ".htm", ".py", ".dll", ".msi"}
_ALLOWED_UPLOAD_EXTS = {
    ".jpg", ".jpeg", ".png", ".webp",
    ".mp4", ".webm", ".mov",
    ".wav", ".mp3", ".ogg", ".m4a",
}


async def _read_upload_bounded(
    upload: UploadFile, *, allowed_prefixes: tuple[str, ...]
) -> tuple[bytes, str, str]:
    filename = Path(upload.filename or "upload.bin").name
    ext = Path(filename).suffix.lower()
    if ext in _FORBIDDEN_UPLOAD_EXTS or (ext and ext not in _ALLOWED_UPLOAD_EXTS):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported or unsafe file extension '{ext or 'none'}'",
        )
    content_type = upload.content_type or "application/octet-stream"
    if (
        not any(content_type.startswith(prefix) for prefix in allowed_prefixes)
        and content_type != "application/octet-stream"
    ):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported content type '{content_type}' for {filename}",
        )
    data = await upload.read()
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_PAYLOAD_TOO_LARGE,
            detail=f"File exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB upload limit",
        )
    return data, filename, content_type


def _save_upload_artifact(sub_dir: str, filename: str, content: bytes) -> str:
    target_dir = get_upload_dir() / sub_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(filename).suffix.lower()
    if ext not in _ALLOWED_UPLOAD_EXTS:
        ext = ".bin"
    rel = f"{sub_dir}/{uuid.uuid4().hex}{ext}"
    (get_upload_dir() / rel).write_bytes(content)
    return rel


def _delete_upload_artifact(rel_path: str | None) -> None:
    if not rel_path:
        return
    try:
        target = (get_upload_dir().resolve() / rel_path).resolve()
        if target.is_relative_to(get_upload_dir().resolve()) and target.is_file():
            target.unlink(missing_ok=True)
    except Exception:
        pass


def _image_thumbnail_b64(raw_bytes: bytes, mime_type: str) -> str | None:
    try:
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        img.thumbnail((420, 420))
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=78)
        return f"data:image/jpeg;base64,{base64.b64encode(out.getvalue()).decode('ascii')}"
    except Exception:
        if len(raw_bytes) <= 220_000 and mime_type.startswith("image/"):
            return f"data:{mime_type};base64,{base64.b64encode(raw_bytes).decode('ascii')}"
        return None


def _video_thumbnail_b64(raw_bytes: bytes, filename: str) -> str | None:
    frame = _extract_video_keyframe(raw_bytes, filename)
    if frame:
        return _image_thumbnail_b64(frame, "image/jpeg")
    return None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_m1_db()
    yield


app = FastAPI(
    title="Campus Helpdesk Module 1 — Multimodal Intake, Smart Routing & Operations",
    version="3.0.0",
    description="KL University Campus Helpdesk: Multimodal complaint triage, scope isolation, circulars & dashboards.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_origin_regex=r"^https://[a-z0-9\-]+\.trycloudflare\.com$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Provider-Mode", "X-Storage-Backend"],
)

register_json_error_handlers(app)


@app.get("/health", response_model=Module1HealthResponse, tags=["health"])
@app.get("/api/v1/m1/health", response_model=Module1HealthResponse, tags=["health"])
async def health(response: Response) -> Module1HealthResponse:
    backend = init_m1_db()
    response.headers["X-Storage-Backend"] = backend
    return Module1HealthResponse(
        status="ok",
        service="module_1",
        storage_backend=backend,
        provider_mode=get_provider_mode_config(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        last_provider_error=get_last_provider_error(),
        circulars_loaded=len(list_circulars()),
    )


# ---------------------------------------------------------------------------
# Strict Rubric Multimodal Endpoints (Module 1 Contracts)
# ---------------------------------------------------------------------------
@app.post("/api/v1/m1/text", response_model=TextAnswerResponse, tags=["module1"])
async def m1_text_question(
    payload: TextQuestionRequest,
    response: Response,
    _current_user: AuthenticatedUser = Depends(get_current_user),
) -> TextAnswerResponse:
    backend = init_m1_db()
    result, provider_used = await answer_campus_question(payload.question)
    response.headers["X-Provider-Mode"] = provider_used
    response.headers["X-Storage-Backend"] = backend
    return result


def _parse_bool_flag(raw: str | bool | None) -> bool:
    if isinstance(raw, bool):
        return raw
    if raw is None:
        return False
    return str(raw).strip().lower() in ("true", "1", "yes", "on")


@app.post("/api/v1/m1/tickets/preview-route", response_model=PreviewRouteResponse, tags=["module1"])
@app.post("/api/v1/tickets/preview-route", response_model=PreviewRouteResponse, tags=["tickets"])
async def preview_route_endpoint(
    payload: PreviewRouteRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> PreviewRouteResponse:
    """Live non-mutating route preview & cross-block mismatch checker for Report a Problem."""
    result = preview_ticket_routing(
        text=payload.text,
        selected_block=payload.selected_block,
        user=current_user,
    )
    return PreviewRouteResponse(**result)


@app.post("/api/v1/m1/audio", response_model=AudioComplaintResponse, tags=["module1"])
async def m1_audio_complaint(
    response: Response,
    file: UploadFile = File(...),
    hostel_block: str | None = Form(default=None),
    transcript_hint: str | None = Form(default=None),
    note: str | None = Form(default=None),
    allow_location_override: str | None = Form(default=None),
    override_reason: str | None = Form(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> AudioComplaintResponse:
    backend = init_m1_db()
    allowed_scope = assert_student_can_select_scope(current_user, hostel_block)
    raw_bytes, filename, content_type = await _read_upload_bounded(
        file,
        allowed_prefixes=("audio/", "video/webm"),
    )
    effective_hint = transcript_hint or note
    analysis, provider_used = await analyze_audio_complaint(
        file_bytes=raw_bytes,
        filename=filename,
        mime_type=content_type,
        hostel_block=allowed_scope,
        transcript_hint=effective_hint,
    )

    # Check block-lock AFTER transcription so spoken cross-hostel spoofing returns 403 and saves ZERO file!
    routing = resolve_ticket_routing(
        text=f"{analysis['transcript']} {effective_hint or ''}".strip(),
        selected_scope=allowed_scope,
        user_home_hostel=current_user.hostel_block,
        category_override=analysis["category"],
        urgency_override=analysis["urgency"],
        enforce_student_block_lock=True,
        student_role=current_user.role,
        allow_location_override=_parse_bool_flag(allow_location_override),
        override_reason=override_reason,
    )

    audio_rel_path = _save_upload_artifact("audio", filename, raw_bytes)
    ticket_rec = create_ticket(
        title=routing.title,
        department=routing.department,
        category=routing.category,
        urgency=routing.urgency,
        owner_id=current_user.user_id,
        owner_name=current_user.full_name or current_user.email,
        owner_hostel=current_user.hostel_block,
        assigned_scope=routing.resolved_scope,
        location_detail=routing.location_detail,
        location_override_reason=routing.location_override_reason,
        location_override_used=routing.location_override_used,
        detected_text_block=routing.detected_text_block,
        final_routed_block=routing.final_routed_block,
        assigned_warden=routing.assigned_warden,
        assigned_handler=routing.assigned_handler,
        summary=analysis["summary"],
        transcript=analysis["transcript"],
        source_modality="audio",
        provider_used=provider_used,
        provider_error=analysis.get("provider_error"),
        confidence=analysis["confidence"],
        needs_review=analysis["needs_review"],
        sla_hours=routing.sla_hours,
        sla_due_at=routing.sla_due_at,
        escalated=routing.escalated,
        escalated_cross_block=routing.escalated_cross_block,
        attachment_relpath=audio_rel_path,
        attachment_mime=content_type,
        media_metadata=analysis["media_metadata"],
    )

    response.headers["X-Provider-Mode"] = provider_used
    response.headers["X-Storage-Backend"] = backend
    return AudioComplaintResponse(
        transcript=analysis["transcript"],
        category=routing.category,
        urgency=routing.urgency,
        ticket=AudioTicketPayload(
            ticket_id=ticket_rec.ticket_id,
            title=ticket_rec.title,
            department=ticket_rec.department,
            status=ticket_rec.status,
            owner_id=ticket_rec.owner_id,
            summary=ticket_rec.summary,
        ),
    )


@app.post("/api/v1/m1/video", response_model=VideoRulesResponse, tags=["module1"])
async def m1_video_rules(
    response: Response,
    file: UploadFile = File(...),
    context_note: str | None = Form(default=None),
    _current_user: AuthenticatedUser = Depends(get_current_user),
) -> VideoRulesResponse:
    """Orientation / Rules Video Briefing & Quiz endpoint (Campus Rules section)."""
    backend = init_m1_db()
    raw_bytes, filename, content_type = await _read_upload_bounded(
        file,
        allowed_prefixes=("video/",),
    )
    _save_upload_artifact("video", filename, raw_bytes)

    result, provider_used = await analyze_rules_video(
        file_bytes=raw_bytes,
        filename=filename,
        mime_type=content_type,
        context_note=context_note,
    )
    response.headers["X-Provider-Mode"] = provider_used
    response.headers["X-Storage-Backend"] = backend
    return result


@app.post("/api/v1/m1/image", response_model=ImageComplaintResponse, tags=["module1"])
async def m1_image_complaint(
    response: Response,
    file: UploadFile = File(...),
    hostel_block: str | None = Form(default=None),
    description_hint: str | None = Form(default=None),
    allow_location_override: str | None = Form(default=None),
    override_reason: str | None = Form(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ImageComplaintResponse:
    backend = init_m1_db()
    # Hard block cross-hostel BEFORE saving file or calling paid Gemini Vision API!
    block = assert_student_can_select_scope(current_user, hostel_block)
    if description_hint:
        resolve_ticket_routing(
            text=description_hint,
            selected_scope=block,
            user_home_hostel=current_user.hostel_block,
            enforce_student_block_lock=True,
            student_role=current_user.role,
            allow_location_override=_parse_bool_flag(allow_location_override),
            override_reason=override_reason,
        )
    raw_bytes, filename, content_type = await _read_upload_bounded(
        file,
        allowed_prefixes=("image/",),
    )
    _save_upload_artifact("images", filename, raw_bytes)

    result, provider_used, _extra = await analyze_complaint_image(
        file_bytes=raw_bytes,
        filename=filename,
        mime_type=content_type,
        hostel_block=block,
        description_hint=description_hint,
    )
    response.headers["X-Provider-Mode"] = provider_used
    response.headers["X-Storage-Backend"] = backend
    return result


# ---------------------------------------------------------------------------
# Direct Ticket Creation Endpoints (Text, Photo, Video -> Real Routed Tickets)
# ---------------------------------------------------------------------------
@app.post(
    "/api/v1/tickets/text",
    response_model=TicketRecord,
    status_code=status.HTTP_201_CREATED,
    tags=["tickets"],
)
async def create_text_ticket(
    payload: TextComplaintRequest,
    response: Response,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TicketRecord:
    backend = init_m1_db()
    allowed_scope = assert_student_can_select_scope(current_user, payload.hostel_block)
    routing = resolve_ticket_routing(
        text=payload.complaint_text,
        selected_scope=allowed_scope,
        user_home_hostel=current_user.hostel_block,
        sub_location_hint=f"Room {payload.room_number}" if payload.room_number else None,
        enforce_student_block_lock=True,
        student_role=current_user.role,
        allow_location_override=payload.allow_location_override,
        override_reason=payload.override_reason,
    )
    analysis, provider_used, err_reason = await analyze_text_complaint(payload.complaint_text)
    routing = resolve_ticket_routing(
        text=payload.complaint_text,
        selected_scope=allowed_scope,
        user_home_hostel=current_user.hostel_block,
        category_override=analysis["category"],
        urgency_override=analysis["urgency"],
        sub_location_hint=f"Room {payload.room_number}" if payload.room_number else None,
        enforce_student_block_lock=True,
        student_role=current_user.role,
        allow_location_override=payload.allow_location_override,
        override_reason=payload.override_reason,
    )

    ticket_rec = create_ticket(
        title=routing.title,
        department=routing.department,
        category=routing.category,
        urgency=routing.urgency,
        owner_id=current_user.user_id,
        owner_name=current_user.full_name or current_user.email,
        owner_hostel=current_user.hostel_block,
        assigned_scope=routing.resolved_scope,
        location_detail=routing.location_detail,
        location_override_reason=routing.location_override_reason,
        location_override_used=routing.location_override_used,
        detected_text_block=routing.detected_text_block,
        final_routed_block=routing.final_routed_block,
        assigned_warden=routing.assigned_warden,
        assigned_handler=routing.assigned_handler,
        summary=analysis["summary"],
        transcript=payload.complaint_text,
        source_modality="text",
        provider_used=provider_used,
        provider_error=err_reason,
        confidence=analysis["confidence"],
        needs_review=analysis["needs_review"],
        sla_hours=routing.sla_hours,
        sla_due_at=routing.sla_due_at,
        escalated=routing.escalated,
        escalated_cross_block=routing.escalated_cross_block,
        media_metadata={"room_number": payload.room_number},
    )
    response.headers["X-Provider-Mode"] = provider_used
    response.headers["X-Storage-Backend"] = backend
    return ticket_rec


@app.post(
    "/api/v1/tickets/image",
    response_model=TicketRecord,
    status_code=status.HTTP_201_CREATED,
    tags=["tickets"],
)
async def create_image_ticket(
    response: Response,
    file: UploadFile = File(...),
    hostel_block: str | None = Form(default=None),
    description_hint: str | None = Form(default=None),
    allow_location_override: str | None = Form(default=None),
    override_reason: str | None = Form(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TicketRecord:
    backend = init_m1_db()
    allow_ovr = _parse_bool_flag(allow_location_override)
    # Hard block cross-hostel BEFORE saving uploaded file or invoking paid Gemini Vision API!
    preview_block = assert_student_can_select_scope(current_user, hostel_block)
    if description_hint:
        resolve_ticket_routing(
            text=description_hint,
            selected_scope=preview_block,
            user_home_hostel=current_user.hostel_block,
            enforce_student_block_lock=True,
            student_role=current_user.role,
            allow_location_override=allow_ovr,
            override_reason=override_reason,
        )
    raw_bytes, filename, content_type = await _read_upload_bounded(
        file, allowed_prefixes=("image/",)
    )
    vision_res, provider_used, extra = await analyze_complaint_image(
        file_bytes=raw_bytes,
        filename=filename,
        mime_type=content_type,
        hostel_block=preview_block,
        description_hint=description_hint,
    )

    combined_text = f"{vision_res.issue_type} {vision_res.location_hint} {description_hint or ''}".strip()
    routing = resolve_ticket_routing(
        text=combined_text,
        selected_scope=preview_block,
        user_home_hostel=current_user.hostel_block,
        category_override=extra.get("category") or None,
        urgency_override=vision_res.severity,
        custom_title=f"{vision_res.issue_type} — {preview_block}" if provider_used == "gemini" else None,
        enforce_student_block_lock=True,
        student_role=current_user.role,
        allow_location_override=allow_ovr,
        override_reason=override_reason,
    )
    rel_path = _save_upload_artifact("images", filename, raw_bytes)

    ticket_rec = create_ticket(
        title=routing.title,
        department=routing.department,
        category=routing.category,
        urgency=routing.urgency,
        owner_id=current_user.user_id,
        owner_name=current_user.full_name or current_user.email,
        owner_hostel=current_user.hostel_block,
        assigned_scope=routing.resolved_scope,
        location_detail=routing.location_detail,
        location_override_reason=routing.location_override_reason,
        location_override_used=routing.location_override_used,
        detected_text_block=routing.detected_text_block,
        final_routed_block=routing.final_routed_block,
        assigned_warden=routing.assigned_warden,
        assigned_handler=routing.assigned_handler,
        summary=extra.get("visual_summary") or vision_res.issue_type,
        transcript=description_hint,
        source_modality="image",
        provider_used=provider_used,
        provider_error=extra.get("provider_error"),
        confidence="high" if not extra.get("needs_review") else "low",
        needs_review=bool(extra.get("needs_review", False)),
        sla_hours=routing.sla_hours,
        sla_due_at=routing.sla_due_at,
        escalated=routing.escalated,
        escalated_cross_block=routing.escalated_cross_block,
        attachment_relpath=rel_path,
        attachment_mime=content_type,
        media_preview_b64=_image_thumbnail_b64(raw_bytes, content_type),
        media_metadata={"filename": filename, "location_hint": vision_res.location_hint},
    )
    response.headers["X-Provider-Mode"] = provider_used
    response.headers["X-Storage-Backend"] = backend
    return ticket_rec


@app.post(
    "/api/v1/tickets/video",
    response_model=TicketRecord,
    status_code=status.HTTP_201_CREATED,
    tags=["tickets"],
)
async def create_video_ticket(
    response: Response,
    file: UploadFile = File(...),
    hostel_block: str | None = Form(default=None),
    context_note: str | None = Form(default=None),
    allow_location_override: str | None = Form(default=None),
    override_reason: str | None = Form(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TicketRecord:
    """Student video complaint intake (NO MCQs — creates a real routed ticket)."""
    backend = init_m1_db()
    allow_ovr = _parse_bool_flag(allow_location_override)
    allowed_scope = assert_student_can_select_scope(current_user, hostel_block)
    if context_note:
        resolve_ticket_routing(
            text=context_note,
            selected_scope=allowed_scope,
            user_home_hostel=current_user.hostel_block,
            enforce_student_block_lock=True,
            student_role=current_user.role,
            allow_location_override=allow_ovr,
            override_reason=override_reason,
        )
    raw_bytes, filename, content_type = await _read_upload_bounded(
        file, allowed_prefixes=("video/",)
    )
    analysis, provider_used = await analyze_video_complaint(
        file_bytes=raw_bytes,
        filename=filename,
        mime_type=content_type,
        context_note=context_note,
    )

    combined_text = f"{analysis['issue_type']} {analysis['summary']} {context_note or ''}".strip()
    routing = resolve_ticket_routing(
        text=combined_text,
        selected_scope=allowed_scope,
        user_home_hostel=current_user.hostel_block,
        category_override=analysis["category"],
        urgency_override=analysis["urgency"],
        enforce_student_block_lock=True,
        student_role=current_user.role,
        allow_location_override=allow_ovr,
        override_reason=override_reason,
    )
    video_rel_path = _save_upload_artifact("video", filename, raw_bytes)

    ticket_rec = create_ticket(
        title=routing.title,
        department=routing.department,
        category=routing.category,
        urgency=routing.urgency,
        owner_id=current_user.user_id,
        owner_name=current_user.full_name or current_user.email,
        owner_hostel=current_user.hostel_block,
        assigned_scope=routing.resolved_scope,
        location_detail=routing.location_detail,
        location_override_reason=routing.location_override_reason,
        location_override_used=routing.location_override_used,
        detected_text_block=routing.detected_text_block,
        final_routed_block=routing.final_routed_block,
        assigned_warden=routing.assigned_warden,
        assigned_handler=routing.assigned_handler,
        summary=analysis["summary"],
        transcript=context_note,
        source_modality="video",
        provider_used=provider_used,
        provider_error=analysis.get("provider_error"),
        confidence=analysis["confidence"],
        needs_review=analysis["needs_review"],
        sla_hours=routing.sla_hours,
        sla_due_at=routing.sla_due_at,
        attachment_relpath=video_rel_path,
        attachment_mime=content_type,
        media_preview_b64=_video_thumbnail_b64(raw_bytes, filename),
        media_metadata=analysis["media_metadata"],
    )
    response.headers["X-Provider-Mode"] = provider_used
    response.headers["X-Storage-Backend"] = backend
    return ticket_rec


# ---------------------------------------------------------------------------
# Role-Enforced Ticket Operations & Dashboards
# ---------------------------------------------------------------------------
@app.get("/api/v1/tickets", response_model=TicketListResponse, tags=["tickets"])
async def list_routed_tickets(
    response: Response,
    category: str | None = Query(default=None),
    urgency: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    scope: str | None = Query(default=None),
    needs_review: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TicketListResponse:
    backend = init_m1_db()
    response.headers["X-Storage-Backend"] = backend
    items = list_tickets_for_user(
        current_user,
        category=category,
        urgency=urgency,
        status_filter=status_filter,
        scope_filter=scope,
        needs_review=needs_review,
        search=search,
    )
    return TicketListResponse(tickets=items, total=len(items))


@app.get("/api/v1/tickets/similar", response_model=list[TicketRecord], tags=["tickets"])
async def list_similar_active_tickets(
    text: str = Query(min_length=4, max_length=500),
    hostel_block: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[TicketRecord]:
    routing = resolve_ticket_routing(
        text=text,
        selected_scope=hostel_block,
        user_home_hostel=current_user.hostel_block,
    )
    own_tickets = list_tickets_for_user(current_user)
    words = {w for w in routing.title.lower().split() if len(w) > 3}
    q_words = {w for w in text.lower().split() if len(w) > 3} | words
    matches: list[TicketRecord] = []
    for t in own_tickets:
        if t.status in ("resolved", "closed"):
            continue
        if t.assigned_scope != routing.resolved_scope and t.category != routing.category:
            continue
        t_words = set(f"{t.title} {t.summary}".lower().split())
        if len(q_words & t_words) >= 2 or (t.category == routing.category and t.assigned_scope == routing.resolved_scope):
            matches.append(t)
    return matches[:3]


@app.get("/api/v1/tickets/export/csv", tags=["tickets"])
async def export_tickets_csv(
    current_user: AuthenticatedUser = Depends(require_roles("warden", "admin")),
):
    items = list_tickets_for_user(current_user)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "ticket_id",
            "title",
            "category",
            "urgency",
            "status",
            "assigned_scope",
            "location_detail",
            "owner_name",
            "assigned_handler",
            "assigned_technician",
            "created_at",
            "updated_at",
        ]
    )
    for t in items:
        writer.writerow(
            [
                t.ticket_id,
                t.title,
                t.category,
                t.urgency,
                t.status,
                t.assigned_scope,
                t.location_detail or "",
                t.owner_name,
                t.assigned_handler or "",
                t.assigned_technician or "",
                t.created_at,
                t.updated_at,
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=campus_tickets.csv"},
    )


@app.get("/api/v1/tickets/{ticket_id}", response_model=TicketRecord, tags=["tickets"])
async def get_single_ticket(
    ticket_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TicketRecord:
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found",
        )
    ensure_ticket_access(
        current_user,
        owner_id=record.owner_id,
        assigned_warden=record.assigned_warden,
        ticket_hostel_block=record.hostel_block,
        ticket_scope=record.assigned_scope,
        ticket_category=record.category,
        ticket_status=record.status,
    )
    return record


@app.get("/api/v1/tickets/{ticket_id}/events", response_model=list[TicketEventRecord], tags=["tickets"])
async def get_ticket_audit_events(
    ticket_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[TicketEventRecord]:
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found",
        )
    ensure_ticket_access(
        current_user,
        owner_id=record.owner_id,
        assigned_warden=record.assigned_warden,
        ticket_hostel_block=record.hostel_block,
        ticket_scope=record.assigned_scope,
        ticket_category=record.category,
        ticket_status=record.status,
    )
    return list_ticket_events(
        ticket_id=ticket_id,
        include_internal=(current_user.role in ("warden", "admin")),
    )


@app.post("/api/v1/tickets/{ticket_id}/comments", response_model=TicketEventRecord, tags=["tickets"])
async def add_ticket_comment(
    ticket_id: str,
    payload: TicketCommentRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TicketEventRecord:
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found",
        )
    ensure_ticket_access(
        current_user,
        owner_id=record.owner_id,
        assigned_warden=record.assigned_warden,
        ticket_hostel_block=record.hostel_block,
        ticket_scope=record.assigned_scope,
        ticket_category=record.category,
        ticket_status=record.status,
    )
    if payload.is_internal and current_user.role == "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Students cannot post internal staff-only notes",
        )
    if record.status in ("closed", "cancelled"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot comment on a terminal ticket in status '{record.status}'",
        )
    return append_ticket_event(
        ticket_id=ticket_id,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
        event_type="internal_note" if payload.is_internal else "comment_added",
        details={
            "comment": payload.comment.strip(),
            "actor_name": current_user.full_name,
            "is_internal": bool(payload.is_internal),
        },
    )


@app.get("/api/v1/tickets/{ticket_id}/attachment", tags=["tickets"])
async def get_ticket_attachment(
    ticket_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    ensure_ticket_access(
        current_user,
        owner_id=record.owner_id,
        assigned_warden=record.assigned_warden,
        ticket_hostel_block=record.hostel_block,
        ticket_scope=record.assigned_scope,
        ticket_category=record.category,
        ticket_status=record.status,
    )
    if not record.attachment_relpath:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No attachment on ticket")
    upload_root = get_upload_dir().resolve()
    target = (upload_root / record.attachment_relpath).resolve()
    if not target.is_relative_to(upload_root) or not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attachment file missing")
    return FileResponse(
        path=str(target),
        media_type=record.attachment_mime or "application/octet-stream",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@app.post("/api/v1/tickets/{ticket_id}/confirm", response_model=TicketRecord, tags=["tickets"])
@app.post("/api/v1/tickets/{ticket_id}/confirm-close", response_model=TicketRecord, tags=["tickets"])
async def confirm_close_with_rating(
    ticket_id: str,
    payload: TicketConfirmCloseRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TicketRecord:
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    if record.owner_id != current_user.user_id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the ticket owner can rate and close")
    if record.status == "closed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ticket is already closed and rated")
    if record.status != "resolved":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot confirm resolution while ticket is in status '{record.status}' (must be 'resolved')",
        )
    updated = confirm_close_ticket(
        ticket_id,
        actor_id=current_user.user_id,
        rating=payload.rating,
        feedback=payload.feedback,
    )
    assert updated is not None
    return updated


@app.patch("/api/v1/tickets/{ticket_id}/cancel", response_model=TicketRecord, tags=["tickets"])
@app.post("/api/v1/tickets/{ticket_id}/cancel", response_model=TicketRecord, tags=["tickets"])
async def student_cancel_ticket(
    ticket_id: str,
    payload: TicketCancelRequest | None = None,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TicketRecord:
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    if record.owner_id != current_user.user_id and current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the ticket owner can cancel")
    if record.status != "open":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only pending ('open') tickets can be withdrawn; current status is '{record.status}'",
        )
    updated = cancel_open_ticket(
        ticket_id,
        actor_id=current_user.user_id,
        reason=payload.reason if payload else None,
    )
    assert updated is not None
    return updated


@app.post("/api/v1/tickets/{ticket_id}/assign", response_model=TicketRecord, tags=["tickets"])
async def assign_ticket_technician(
    ticket_id: str,
    payload: TicketAssignRequest,
    authorized: AuthenticatedUser = Depends(require_roles("warden", "admin")),
) -> TicketRecord:
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    ensure_ticket_access(
        authorized,
        owner_id=record.owner_id,
        assigned_warden=record.assigned_warden,
        ticket_hostel_block=record.hostel_block,
        ticket_scope=record.assigned_scope,
        ticket_category=record.category,
        ticket_status=record.status,
    )
    if record.status in ("closed", "cancelled"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot modify a closed/cancelled ticket")
    updated = update_ticket(
        ticket_id,
        actor_id=authorized.user_id,
        actor_role=authorized.role,
        new_status="assigned",
        assigned_technician=payload.assigned_technician,
    )
    assert updated is not None
    return updated


@app.post("/api/v1/tickets/{ticket_id}/resolve", response_model=TicketRecord, tags=["tickets"])
async def resolve_ticket(
    ticket_id: str,
    payload: TicketResolveRequest,
    authorized: AuthenticatedUser = Depends(require_roles("warden", "admin")),
) -> TicketRecord:
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    ensure_ticket_access(
        authorized,
        owner_id=record.owner_id,
        assigned_warden=record.assigned_warden,
        ticket_hostel_block=record.hostel_block,
        ticket_scope=record.assigned_scope,
        ticket_category=record.category,
        ticket_status=record.status,
    )
    if record.status in ("closed", "cancelled"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot resolve a closed/cancelled ticket")
    updated = update_ticket(
        ticket_id,
        actor_id=authorized.user_id,
        actor_role=authorized.role,
        new_status="resolved",
        resolution_note=payload.resolution_note,
    )
    assert updated is not None
    return updated


@app.post("/api/v1/tickets/{ticket_id}/escalate", response_model=TicketRecord, tags=["tickets"])
async def escalate_ticket(
    ticket_id: str,
    payload: TicketEscalateRequest,
    authorized: AuthenticatedUser = Depends(require_roles("warden", "admin")),
) -> TicketRecord:
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    ensure_ticket_access(
        authorized,
        owner_id=record.owner_id,
        assigned_warden=record.assigned_warden,
        ticket_hostel_block=record.hostel_block,
        ticket_scope=record.assigned_scope,
        ticket_category=record.category,
        ticket_status=record.status,
    )
    if record.status in ("closed", "cancelled"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot escalate a closed/cancelled ticket")
    updated = update_ticket(
        ticket_id,
        actor_id=authorized.user_id,
        actor_role=authorized.role,
        escalated=True,
        resolution_note=f"Escalated to Admin: {payload.reason}",
    )
    assert updated is not None
    return updated


@app.post("/api/v1/tickets/{ticket_id}/reopen", response_model=TicketRecord, tags=["tickets"])
async def reopen_ticket(
    ticket_id: str,
    payload: TicketReopenRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TicketRecord:
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    ensure_ticket_access(
        current_user,
        owner_id=record.owner_id,
        assigned_warden=record.assigned_warden,
        ticket_hostel_block=record.hostel_block,
        ticket_scope=record.assigned_scope,
        ticket_category=record.category,
        ticket_status=record.status,
    )
    if record.status not in ("resolved", "reopened"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only resolved tickets can be reopened; current status is '{record.status}'",
        )
    new_reopen_count = record.reopen_count + 1
    auto_escalate = new_reopen_count >= 4
    from datetime import datetime, timedelta, timezone

    reset_due = (datetime.now(timezone.utc) + timedelta(hours=record.sla_hours or 24)).isoformat()
    updated = update_ticket(
        ticket_id,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
        new_status="reopened",
        reopen_count=new_reopen_count,
        escalated=auto_escalate or record.escalated,
        sla_due_at=reset_due,
        resolution_note=f"Reopened ({new_reopen_count}): {payload.reason}",
    )
    assert updated is not None
    return updated


@app.patch("/api/v1/tickets/{ticket_id}", response_model=TicketRecord, tags=["tickets"])
@app.patch("/api/v1/tickets/{ticket_id}/status", response_model=TicketRecord, tags=["tickets"])
async def patch_ticket_status(
    ticket_id: str,
    payload: TicketStatusUpdateRequest,
    authorized: AuthenticatedUser = Depends(require_roles("warden", "admin")),
) -> TicketRecord:
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ticket '{ticket_id}' not found",
        )
    ensure_ticket_access(
        authorized,
        owner_id=record.owner_id,
        assigned_warden=record.assigned_warden,
        ticket_hostel_block=record.hostel_block,
        ticket_scope=record.assigned_scope,
        ticket_category=record.category,
        ticket_status=record.status,
    )
    if record.status in ("closed", "cancelled"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot modify terminal ticket in status '{record.status}'",
        )
    if payload.status == "resolved" and (not payload.resolution_note or len(payload.resolution_note.strip()) < 10):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A resolution_note of at least 10 characters is required to resolve a ticket",
        )
    updated = update_ticket(
        ticket_id,
        actor_id=authorized.user_id,
        actor_role=authorized.role,
        new_status=payload.status,
        new_urgency=payload.urgency,
        assigned_department=payload.assigned_department,
        assigned_handler=payload.assigned_handler,
        assigned_technician=payload.assigned_technician,
        resolution_note=payload.resolution_note,
    )
    assert updated is not None
    return updated


@app.post("/api/v1/tickets/{ticket_id}/transfer", response_model=TicketRecord, tags=["tickets"])
async def transfer_ticket(
    ticket_id: str,
    payload: TicketTransferRequest,
    authorized: AuthenticatedUser = Depends(require_roles("warden", "admin")),
) -> TicketRecord:
    record = get_ticket(ticket_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    ensure_ticket_access(
        authorized,
        owner_id=record.owner_id,
        assigned_warden=record.assigned_warden,
        ticket_hostel_block=record.hostel_block,
        ticket_scope=record.assigned_scope,
        ticket_category=record.category,
        ticket_status=record.status,
    )
    if record.status in ("closed", "cancelled"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot transfer a terminal ticket")
    if authorized.role == "warden" and payload.target_scope in ("Hostel-A", "Hostel-B", "Hostel-C") and payload.target_scope != authorized.assigned_scope:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Wardens can only transfer tickets to Central-Mess, Campus-Common, or their own hostel block. Contact Admin for cross-hostel reassignment.",
        )
    updated = transfer_ticket_scope(
        ticket_id,
        actor_id=authorized.user_id,
        actor_role=authorized.role,
        target_scope=payload.target_scope,
        reason=payload.reason,
    )
    assert updated is not None
    return updated


# ---------------------------------------------------------------------------
# Dashboard Summary, Bulletins & Notifications
# ---------------------------------------------------------------------------
@app.get("/api/v1/dashboard/summary", tags=["dashboard"])
async def dashboard_summary(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    return get_dashboard_summary_for_user(current_user)


@app.get("/api/v1/notifications", response_model=list[TicketEventRecord], tags=["dashboard"])
async def notifications(
    limit: int = Query(default=15, ge=1, le=50),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[TicketEventRecord]:
    return get_notifications_for_user(current_user, limit=limit)


@app.get("/api/v1/circulars", response_model=list[CircularItem], tags=["circulars"])
async def public_list_circulars(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[CircularItem]:
    if current_user.role == "admin":
        return list_circulars()
    return list_circulars(scope_filter=current_user.assigned_scope or current_user.hostel_block)


@app.post("/api/v1/block-notices", response_model=CircularItem, tags=["circulars"])
async def create_block_notice(
    payload: CircularItem,
    authorized: AuthenticatedUser = Depends(require_roles("warden", "admin")),
) -> CircularItem:
    """Scoped hostel/mess block notice (never mutates university-wide circulars)."""
    if authorized.role == "warden":
        payload.target_scope = authorized.assigned_scope or authorized.hostel_block or "Hostel-A"
    return upsert_circular(payload)


@app.post("/api/v1/circulars", response_model=CircularItem, tags=["circulars"])
async def create_or_update_bulletin(
    payload: CircularItem,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> CircularItem:
    """Admin-only university circular creation/update."""
    return upsert_circular(payload)


@app.delete("/api/v1/circulars/{circular_id}", tags=["circulars"])
async def public_delete_circular(
    circular_id: str,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> dict[str, bool]:
    if not delete_circular(circular_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Circular not found")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Admin Governance & Live System Diagnostics (Admin Only)
# ---------------------------------------------------------------------------
@app.get("/api/v1/admin/audit-events", response_model=list[TicketEventRecord], tags=["admin"])
async def admin_all_audit_events(
    limit: int = Query(default=100, ge=1, le=500),
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> list[TicketEventRecord]:
    return list_ticket_events(ticket_id=None, limit=limit)


@app.get("/api/v1/admin/circulars", response_model=list[CircularItem], tags=["admin"])
async def admin_list_circulars(
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> list[CircularItem]:
    return list_circulars()


@app.post("/api/v1/admin/circulars", response_model=CircularItem, tags=["admin"])
async def admin_upsert_circular(
    payload: CircularItem,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> CircularItem:
    return upsert_circular(payload)


@app.delete("/api/v1/admin/circulars/{circular_id}", tags=["admin"])
async def admin_delete_circular(
    circular_id: str,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> dict[str, bool]:
    if not delete_circular(circular_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Circular not found")
    return {"deleted": True}


@app.get("/api/v1/admin/users", response_model=list[UserPublic], tags=["admin"])
async def admin_get_users(
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> list[UserPublic]:
    return [
        UserPublic(
            user_id=u["user_id"],
            email=u["email"],
            full_name=u["full_name"],
            role=u["role"],
            hostel_block=u.get("hostel_block"),
            assigned_scope=u.get("assigned_scope") or u.get("hostel_block"),
            roll_number=u.get("roll_number"),
            room_number=u.get("room_number"),
            is_active=bool(u.get("is_active", True)),
            created_at=u["created_at"],
        )
        for u in list_all_users()
    ]


@app.post(
    "/api/v1/admin/wardens",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    tags=["admin"],
)
async def admin_create_warden(
    payload: AdminProvisionWardenRequest,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> UserPublic:
    if get_user_by_email(payload.email) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )
    u = create_user(
        email=payload.email,
        full_name=payload.full_name,
        role="warden",
        hostel_block=payload.hostel_block,
        assigned_scope=payload.hostel_block,
        password=payload.password,
    )
    return UserPublic(
        user_id=u["user_id"],
        email=u["email"],
        full_name=u["full_name"],
        role=u["role"],
        hostel_block=u.get("hostel_block"),
        assigned_scope=u.get("assigned_scope"),
        is_active=bool(u.get("is_active", True)),
        created_at=u["created_at"],
    )


@app.patch("/api/v1/admin/users/{user_id}/hostel", response_model=UserPublic, tags=["admin"])
async def admin_transfer_hostel(
    user_id: str,
    payload: AdminUserHostelRequest,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> UserPublic:
    target = get_user_by_id(user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if target["role"] != "student":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Hostel transfer applies to students only")
    u = update_user_hostel_block(user_id, payload.hostel_block)
    assert u is not None
    return UserPublic(
        user_id=u["user_id"],
        email=u["email"],
        full_name=u["full_name"],
        role=u["role"],
        hostel_block=u.get("hostel_block"),
        assigned_scope=u.get("assigned_scope"),
        is_active=bool(u.get("is_active", True)),
        created_at=u["created_at"],
    )


@app.patch("/api/v1/admin/users/{user_id}/active", response_model=UserPublic, tags=["admin"])
async def admin_toggle_user_active(
    user_id: str,
    payload: AdminUserActiveRequest,
    admin_user: AuthenticatedUser = Depends(require_roles("admin")),
) -> UserPublic:
    if user_id == admin_user.user_id and not payload.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administrators cannot deactivate their own account",
        )
    u = set_user_active(user_id, payload.is_active)
    if u is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return UserPublic(
        user_id=u["user_id"],
        email=u["email"],
        full_name=u["full_name"],
        role=u["role"],
        hostel_block=u.get("hostel_block"),
        assigned_scope=u.get("assigned_scope"),
        is_active=bool(u.get("is_active", True)),
        created_at=u["created_at"],
    )


@app.get("/api/v1/admin/allowlist", response_model=list[AllowlistEntry], tags=["admin"])
async def admin_get_allowlist(
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> list[AllowlistEntry]:
    return [AllowlistEntry(**entry) for entry in list_allowlist()]


@app.post("/api/v1/admin/allowlist", response_model=AllowlistEntry, tags=["admin"])
async def admin_upsert_allowlist(
    payload: AllowlistUpsertRequest,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> AllowlistEntry:
    saved = upsert_allowlist_entry(
        email=payload.email,
        full_name=payload.full_name,
        hostel_block=payload.hostel_block,
        roll_number=payload.roll_number,
        active=payload.active,
    )
    return AllowlistEntry(**saved)


@app.delete("/api/v1/admin/allowlist/{email}", tags=["admin"])
async def admin_delete_allowlist(
    email: str,
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> dict[str, bool]:
    if not remove_allowlist_entry(email):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email not in allowlist")
    return {"deleted": True}


@app.get("/api/v1/admin/diagnostics", tags=["admin"])
async def admin_diagnostics(
    _admin: AuthenticatedUser = Depends(require_roles("admin")),
) -> dict:
    """Admin-only live system & AI provider diagnostics (zero secrets exposed)."""
    backend = get_storage_backend()
    mongo_collections: dict[str, int] = {}
    if backend == "mongodb":
        db = get_mongo_db()
        for col in ("users", "refresh_tokens", "student_allowlist", "tickets", "ticket_events", "circulars"):
            mongo_collections[col] = int(db[col].count_documents({}))

    # Probe Ollama
    ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
    ollama_models: list[str] = []
    ollama_ok = False
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            r = await client.get(f"{ollama_url}/api/tags")
            if r.status_code == 200:
                ollama_ok = True
                ollama_models = [m.get("name", "") for m in r.json().get("models", [])]
    except Exception:
        pass

    # Probe sibling microservices (:8000, :8002, :8003, :8004)
    service_urls = {
        "module_jwt": os.getenv("AUTH_HEALTH_URL", "http://127.0.0.1:8000/health"),
        "module_2": os.getenv("M2_HEALTH_URL", "http://127.0.0.1:8002/health"),
        "module_3": os.getenv("M3_HEALTH_URL", "http://127.0.0.1:8003/health"),
        "module_4": os.getenv("M4_HEALTH_URL", "http://127.0.0.1:8004/health"),
    }
    services_status: dict[str, dict] = {}
    async with httpx.AsyncClient(timeout=2.0) as client:
        for name, url in service_urls.items():
            try:
                r = await client.get(url)
                services_status[name] = {
                    "online": r.status_code == 200,
                    "data": r.json() if r.status_code == 200 else None,
                }
            except Exception:
                services_status[name] = {"online": False, "data": None}

    return {
        "storage_backend": backend,
        "mongodb_collections": mongo_collections,
        "gemini": {
            "configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
            "model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            "last_error": get_last_provider_error(),
        },
        "ollama": {
            "online": ollama_ok,
            "models": ollama_models,
            "configured_model": os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b"),
            "vision_model": os.getenv("OLLAMA_VISION_MODEL", "llava"),
        },
        "services": services_status,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "module_1.backend.main:app",
        host=os.getenv("MODULE1_SERVICE_HOST", "0.0.0.0"),
        port=int(os.getenv("MODULE1_SERVICE_PORT", "8001")),
        reload=True,
    )
