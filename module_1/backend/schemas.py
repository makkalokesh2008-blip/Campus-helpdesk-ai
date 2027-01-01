"""Strict Pydantic v2 schemas for Module 1 multimodal intake, ticketing, dashboards & governance."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field

SeverityLevel = Literal["low", "medium", "high", "critical"]
TicketStatus = Literal["open", "assigned", "in_progress", "resolved", "escalated", "reopened", "closed", "cancelled"]
ConfidenceLevel = Literal["high", "medium", "low"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# 1. Strict Rubric Multimodal Schemas (Non-Negotiable Contracts)
# ---------------------------------------------------------------------------
class TextQuestionRequest(StrictModel):
    question: str = Field(
        min_length=2,
        max_length=2000,
        validation_alias=AliasChoices("question", "query", "text"),
        description="Campus rule, circular, or facility question.",
    )


class TextAnswerResponse(StrictModel):
    answer: str
    source: str


class AudioTicketPayload(StrictModel):
    ticket_id: str
    title: str
    department: str
    status: str
    owner_id: str
    summary: str


class AudioComplaintResponse(StrictModel):
    transcript: str
    category: str
    urgency: SeverityLevel
    ticket: AudioTicketPayload


class VideoMCQItem(StrictModel):
    question: str
    options: list[str] = Field(min_length=2, max_length=6)
    answer: str


class VideoRulesResponse(StrictModel):
    summary: str
    mcqs: list[VideoMCQItem] = Field(min_length=1)


class ImageComplaintResponse(StrictModel):
    issue_type: str
    location_hint: str
    severity: SeverityLevel


# ---------------------------------------------------------------------------
# 2. Production Ticket, Workflow & Dashboard Schemas
# ---------------------------------------------------------------------------
class TextComplaintRequest(StrictModel):
    complaint_text: str = Field(
        min_length=4,
        max_length=2000,
        validation_alias=AliasChoices("complaint_text", "description", "text"),
        description="Direct student complaint text to route into a ticket.",
    )
    hostel_block: str | None = Field(default=None, max_length=64)
    room_number: str | None = Field(default=None, max_length=32)
    allow_location_override: bool = False
    override_reason: str | None = Field(default=None, max_length=120)


class PreviewRouteRequest(StrictModel):
    text: str = Field(default="", max_length=2000)
    selected_block: str | None = Field(default=None, max_length=64)


class PreviewRouteResponse(BaseModel):
    category: str
    department: str
    urgency: SeverityLevel
    user_block: str
    selected_block: str
    allowed_blocks: list[str]
    detected_text_block: str | None = None
    predicted_scope: str
    assigned_handler: str
    cross_block_conflict: bool
    can_override_to_allowed_block: bool
    is_emergency: bool
    message: str


class TicketRecord(BaseModel):
    ticket_id: str
    title: str
    department: str
    category: str
    urgency: SeverityLevel
    status: TicketStatus
    owner_id: str
    owner_name: str
    owner_hostel: str | None = None
    hostel_block: str | None = None
    assigned_scope: str = "Hostel-B"
    location_detail: str | None = None
    location_override_reason: str | None = None
    location_override_used: bool = False
    detected_text_block: str | None = None
    final_routed_block: str | None = None
    assigned_warden: str | None = None
    assigned_handler: str | None = None
    assigned_technician: str | None = None
    summary: str
    transcript: str | None = None
    source_modality: Literal["audio", "image", "video", "text", "seed"] = "text"
    provider_used: str = "gemini"
    provider_error: str | None = None
    confidence: ConfidenceLevel = "high"
    needs_review: bool = False
    sla_hours: int = 24
    sla_due_at: str | None = None
    is_overdue: bool = False
    escalated: bool = False
    escalated_cross_block: bool = False
    reopen_count: int = 0
    possible_duplicate_of: str | None = None
    resolved_at: str | None = None
    rating: int | None = None
    feedback: str | None = None
    attachment_relpath: str | None = None
    attachment_mime: str | None = None
    media_preview_b64: str | None = None
    media_metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class TicketListResponse(BaseModel):
    tickets: list[TicketRecord]
    total: int


class TicketEventRecord(BaseModel):
    event_id: str
    ticket_id: str
    actor_id: str
    actor_role: str
    event_type: str
    details: dict[str, Any] = Field(default_factory=dict)
    timestamp: str


class TicketStatusUpdateRequest(StrictModel):
    status: TicketStatus | None = None
    urgency: SeverityLevel | None = None
    assigned_department: str | None = Field(default=None, max_length=120)
    assigned_handler: str | None = Field(default=None, max_length=120)
    assigned_technician: str | None = Field(default=None, max_length=120)
    resolution_note: str | None = Field(default=None, max_length=500)


class TicketAssignRequest(StrictModel):
    assigned_technician: str = Field(min_length=2, max_length=120)


class TicketResolveRequest(StrictModel):
    resolution_note: str = Field(min_length=10, max_length=600)


class TicketEscalateRequest(StrictModel):
    reason: str = Field(min_length=4, max_length=400)


class TicketCancelRequest(StrictModel):
    reason: str | None = Field(default=None, max_length=300)


class TicketTransferRequest(StrictModel):
    target_scope: Literal["Hostel-A", "Hostel-B", "Hostel-C", "Central-Mess", "Campus-Common"]
    reason: str = Field(min_length=10, max_length=400)


class TicketCommentRequest(StrictModel):
    comment: str = Field(min_length=2, max_length=1000)
    is_internal: bool = False


class TicketReopenRequest(StrictModel):
    reason: str = Field(min_length=4, max_length=400)


class TicketConfirmCloseRequest(StrictModel):
    rating: int = Field(ge=1, le=5)
    feedback: str | None = Field(default=None, max_length=500)


class CircularItem(BaseModel):
    id: str = Field(min_length=2, max_length=40)
    title: str = Field(min_length=3, max_length=200)
    source: str = Field(min_length=3, max_length=200)
    category: str = Field(min_length=2, max_length=64)
    target_scope: str = Field(default="All", max_length=64)
    keywords: list[str] = Field(default_factory=list)
    content: str = Field(min_length=10, max_length=4000)
    updated_at: str | None = None


class Module1HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "module_1"
    storage_backend: Literal["mongodb", "sqlite_fallback"]
    provider_mode: str
    gemini_model: str
    last_provider_error: str | None = None
    circulars_loaded: int
