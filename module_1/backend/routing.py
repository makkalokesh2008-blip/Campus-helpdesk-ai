"""Smart Location, Block-Lock Enforcement, Scope, Department, SLA & Auto-Title Router.

Single source of truth for KL University's Problem Statement #33 strict 3-role routing law:
  - student (Hostel-A/B/C): may submit ONLY for {own hostel, Central-Mess, Campus-Common}.
  - warden (4 scoped): Hostel-A, Hostel-B, Hostel-C, Central-Mess.
  - admin (1): exclusively owns Campus-Common (Academic/Library/Labs/Transport/Gate) + governance.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status

from module_1.backend.schemas import SeverityLevel
from shared.auth import AuthenticatedUser

SLA_HOURS_BY_URGENCY: dict[SeverityLevel, int] = {
    "critical": 2,
    "high": 8,
    "medium": 24,
    "low": 48,
}

HOSTEL_BLOCKS: tuple[str, ...] = ("Hostel-A", "Hostel-B", "Hostel-C")

SCOPE_HANDLER_MAP: dict[str, tuple[str, str, str]] = {
    "Hostel-A": ("war-anitha-a", "warden.a@campus.edu", "Dr. Anitha Rao (Hostel-A Warden)"),
    "Hostel-B": ("war-sharma-b", "warden.b@campus.edu", "Dr. R. K. Sharma (Hostel-B Warden)"),
    "Hostel-C": ("war-karthik-c", "warden.c@campus.edu", "Dr. Karthik Nair (Hostel-C Warden)"),
    "Central-Mess": ("war-meera-mess", "warden.mess@campus.edu", "Prof. Meera Iyer (Central Mess Warden)"),
    "Campus-Common": ("adm-ops-01", "admin@campus.edu", "KL Campus Admin (Campus Desk)"),
}

DEPARTMENT_ROUTING: dict[str, tuple[str, str]] = {
    "mess_food": ("Mess & Dining Committee", "Mess Food Quality & Hygiene Issue"),
    "water_supply": ("Water Works & RO Maintenance", "RO Water Purifier / Supply Issue"),
    "plumbing": ("Plumbing & Water Works", "Plumbing / Washroom Pipe Leak"),
    "electrical": ("Electrical Maintenance", "Electrical Power / Fixture Issue"),
    "sanitation": ("Hostel Housekeeping & Sanitation", "Housekeeping & Sanitation Issue"),
    "security": ("Campus Security & Warden Desk", "Campus Safety / Gate Access Issue"),
    "network": ("Network & IT Services", "Wi-Fi / LAN Connectivity Issue"),
    "carpentry": ("Carpentry & Civil Works", "Room Furniture / Door Lock Repair"),
    "transport": ("Transport & Campus Shuttle", "Campus Shuttle / Bus Issue"),
    "general_inquiry": ("Campus Helpdesk Triage Desk", "Complaint Awaiting Triage"),
}

SAFETY_EMERGENCY_KEYWORDS: tuple[str, ...] = (
    "fire",
    "spark",
    "sparking",
    "short circuit",
    "smoke",
    "electric shock",
    "electrocution",
    "medical emergency",
    "burning smell",
    "assault",
    "intruder",
    "unconscious",
)

DOMAIN_KEYWORD_RULES: list[tuple[str, list[str], SeverityLevel]] = [
    ("electrical", ["spark", "sparking", "short circuit", "shock", "electrocution", "blackout", "burning smell", "fire"], "critical"),
    ("plumbing", ["pipe burst", "ceiling leak", "flooding", "sewage overflow"], "critical"),
    ("security", ["intruder", "assault", "ragging", "emergency", "trespass", "smoke alarm"], "critical"),
    ("mess_food", ["spoiled", "stale", "food poisoning", "cockroach", "insect", "hair in rice", "contaminated", "expired"], "high"),
    ("mess_food", ["mess", "canteen", "dining", "breakfast", "lunch", "dinner", "snacks", "meal", "curry", "roti", "chapati", "rice", "dal", "sambar", "poha", "sick tray", "food hygiene", "unhygienic plate"], "high"),
    ("transport", ["shuttle", "campus bus", "bus #", "route", "pickup", "night safety van", "transport"], "medium"),
    ("water_supply", ["water purifier", "purifier", "ro unit", "ro machine", "ro dispenser", "drinking water", "water cooler", "water supply"], "high"),
    ("plumbing", ["leak", "leakage", "pipe", "tap", "drain", "clog", "washroom", "bathroom", "geyser", "flush", "seepage", "cistern", "paani", "sink"], "high"),
    ("electrical", ["power", "outage", "fan", "light", "flicker", "switch", "switchboard", "socket", "bulb", "ac", "breaker", "mcb", "current", "projector"], "high"),
    ("network", ["wifi", "wi-fi", "internet", "lan", "ethernet", "router", "disconnect", "ssid", "network", "packet loss"], "medium"),
    ("security", ["curfew", "gate", "guard", "cctv", "stranger", "safety", "biometric", "barrier"], "high"),
    ("sanitation", ["garbage", "trash", "dustbin", "sweep", "dirty", "smell", "odor", "mosquito", "pest", "washbasin", "cleaning", "mopping"], "medium"),
    ("carpentry", ["carpentry", "furniture", "cupboard", "hinge", "bed frame", "desk", "chair", "door lock", "window latch", "mortise"], "medium"),
]

_HOSTEL_A_PATTERNS = [
    r"\bhostel[\s\-_]*a\b",
    r"\bh[\s\-_]*a\b",
    r"\bblock[\s\-_]*a\b",
    r"\ba[\s\-_]*block\b",
]
_HOSTEL_B_PATTERNS = [
    r"\bhostel[\s\-_]*b\b",
    r"\bh[\s\-_]*b\b",
    r"\bblock[\s\-_]*b\b",
    r"\bb[\s\-_]*block\b",
]
_HOSTEL_C_PATTERNS = [
    r"\bhostel[\s\-_]*c\b",
    r"\bh[\s\-_]*c\b",
    r"\bblock[\s\-_]*c\b",
    r"\bc[\s\-_]*block\b",
]
_MESS_PATTERNS = [
    r"\bcentral[\s\-_]*mess\b",
    r"\bdining[\s\-_]*hall\b",
    r"\bdining[\s\-_]*plate\b",
    r"\bplate[\s\-_]*counter\b",
    r"\bfood[\s\-_]*counter\b",
    r"\bsick[\s\-_]*tray\b",
    r"\bdining\b",
    r"\bcanteen\b",
    r"\bmess\b",
]
_COMMON_PATTERNS = [
    r"\bacademic[\s\-_]*block\b",
    r"\blibrary\b",
    r"\bcentral[\s\-_]*library\b",
    r"\bclassroom\b",
    r"\bseminar[\s\-_]*hall\b",
    r"\bauditorium\b",
    r"\bshuttle\b",
    r"\bcampus[\s\-_]*bus\b",
    r"\bbus\s*#?\d*\b",
    r"\bmain[\s\-_]*gate\b",
    r"\bparking\b",
    r"\bcampus[\s\-_]*common\b",
    r"\bcomputer[\s\-_]*lab\b",
    r"\blab\s+\d+\b",
]


@dataclass(frozen=True)
class RoutingDecision:
    category: str
    department: str
    urgency: SeverityLevel
    resolved_scope: str
    location_detail: str
    assigned_warden: str
    assigned_handler_email: str
    assigned_handler: str
    location_override_reason: str | None
    title: str
    sla_hours: int
    sla_due_at: str
    matched_domain_rule: bool
    escalated: bool = False
    escalated_cross_block: bool = False


def is_safety_emergency(text: str) -> bool:
    low = text.lower()
    return any(kw in low for kw in SAFETY_EMERGENCY_KEYWORDS)


def classify_domain_text(text: str) -> tuple[str, str, SeverityLevel, str, bool]:
    """Classify complaint text into an accurate campus domain (never defaults to carpentry)."""
    lower = text.lower()
    for category, keywords, urgency in DOMAIN_KEYWORD_RULES:
        if any(
            re.search(rf"\b{re.escape(kw)}\b", lower) if (" " not in kw and "#" not in kw) else kw in lower
            for kw in keywords
        ):
            dept, title = DEPARTMENT_ROUTING[category]
            return category, dept, urgency, title, True

    dept, title = DEPARTMENT_ROUTING["general_inquiry"]
    return "general_inquiry", dept, "medium", title, False


def extract_mentioned_hostels(text: str) -> list[str]:
    """Return every explicit Hostel-A/B/C reference (including abbreviations like H-C, block c, C-block)."""
    low = text.lower()
    found: list[str] = []
    if any(re.search(p, low) for p in _HOSTEL_A_PATTERNS):
        found.append("Hostel-A")
    if any(re.search(p, low) for p in _HOSTEL_B_PATTERNS):
        found.append("Hostel-B")
    if any(re.search(p, low) for p in _HOSTEL_C_PATTERNS):
        found.append("Hostel-C")
    return found


def extract_explicit_scope(text: str) -> str | None:
    """Detect explicit campus location mentions inside complaint text/transcript/hints."""
    low = text.lower()
    hostels = extract_mentioned_hostels(text)
    if hostels:
        return hostels[0]
    if any(re.search(p, low) for p in _MESS_PATTERNS):
        return "Central-Mess"
    if any(re.search(p, low) for p in _COMMON_PATTERNS):
        return "Campus-Common"
    return None


def _mentions_shared_common_area(text: str) -> bool:
    low = text.lower()
    return any(re.search(p, low) for p in _COMMON_PATTERNS)


def _mentions_mess_area(text: str) -> bool:
    low = text.lower()
    return any(re.search(p, low) for p in _MESS_PATTERNS)


def extract_sub_location(text: str) -> str | None:
    """Extract crisp room / floor / wing suffix if mentioned."""
    m_room = re.search(r"\broom\s*(?:no\.?\s*)?([a-z0-9\-]{1,10})\b", text, re.IGNORECASE)
    if m_room:
        return f"Room {m_room.group(1).upper()}"
    m_floor = re.search(r"\b(?:floor\s*(\d+)|(\d+(?:st|nd|rd|th)?)\s*floor)\b", text, re.IGNORECASE)
    if m_floor:
        num = m_floor.group(1) or m_floor.group(2)
        return f"Floor {num}"
    m_wing = re.search(r"\bwing[\s\-]*([a-z0-9]+)\b", text, re.IGNORECASE)
    if m_wing:
        return f"Wing {m_wing.group(1).upper()}"
    if "library" in text.lower():
        return "Central Library"
    if "academic block" in text.lower():
        return "Academic Block"
    if "shuttle" in text.lower() or "bus" in text.lower():
        return "Campus Shuttle / Transport"
    if "main gate" in text.lower():
        return "Main Gate"
    if "pantry" in text.lower():
        return "Pantry"
    if "washroom" in text.lower() or "bathroom" in text.lower():
        return "Washroom"
    return None


def build_clean_title(
    *,
    category: str,
    base_title: str,
    resolved_scope: str,
    sub_location: str | None,
    raw_text: str,
) -> str:
    """Generate a consistent, accurate ticket title that ALWAYS matches resolved_scope."""
    loc = f"{resolved_scope} · {sub_location}" if sub_location else resolved_scope
    low = raw_text.lower()

    if category == "water_supply" or "purifier" in low or "ro " in low:
        return f"RO Water Purifier Malfunction — {loc}"
    if category == "mess_food":
        return f"Central Mess Food / Hygiene Report — {loc}"
    if category == "transport":
        return f"Campus Shuttle / Transport Issue — {loc}"
    if category == "electrical" and ("spark" in low or "fire" in low or "burn" in low):
        return f"Urgent Electrical Spark / Fire Hazard — {loc}"
    if category == "electrical" and "fan" in low:
        return f"Ceiling Fan Malfunction — {loc}"
    if category == "network":
        return f"Wi-Fi / LAN Connectivity Issue — {loc}"
    return f"{base_title} — {loc}"


def normalize_scope_label(raw: str | None) -> str | None:
    if raw is None or not raw.strip():
        return None
    val = raw.strip()
    low = val.lower()
    if low in ("hostel-a", "hostel a", "block-a", "block a", "a-block"):
        return "Hostel-A"
    if low in ("hostel-b", "hostel b", "block-b", "block b", "b-block"):
        return "Hostel-B"
    if low in ("hostel-c", "hostel c", "block-c", "block c", "c-block"):
        return "Hostel-C"
    if low in ("central-mess", "central mess", "mess", "dining hall", "dining"):
        return "Central-Mess"
    if low in ("campus-common", "campus common", "common", "academic", "library", "transport"):
        return "Campus-Common"
    return val


def assert_student_can_select_scope(user: AuthenticatedUser, selected_scope: str | None) -> str:
    """Pre-flight guard called BEFORE saving uploaded media or invoking paid Gemini Vision API.

    Rules:
      - Only `student` may file student complaints (`warden` / `admin` -> HTTP 403).
      - Students may select ONLY {own_hostel, Central-Mess, Campus-Common}.
      - Selecting another hostel block -> HTTP 403 `cross_hostel_forbidden`.
    """
    if user.role != "student":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "role_cannot_file_ticket",
                "message": "Only student accounts can submit complaints. Wardens and Admins manage and resolve assigned tickets.",
            },
        )
    home = normalize_scope_label(user.hostel_block) or "Hostel-A"
    if selected_scope is None or not selected_scope.strip():
        return home

    norm = normalize_scope_label(selected_scope)
    if norm not in ("Hostel-A", "Hostel-B", "Hostel-C", "Central-Mess", "Campus-Common"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "code": "invalid_scope",
                "message": f"Invalid location scope '{selected_scope}'. Choose {home}, Central-Mess, or Campus-Common.",
            },
        )
    if norm in HOSTEL_BLOCKS and norm != home:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "cross_hostel_forbidden",
                "message": (
                    f"You are registered in {home}. You may only submit hostel complaints for "
                    f"{home}, Central-Mess, or Campus-Common (Academic/Library/Transport)."
                ),
            },
        )
    return norm


def resolve_ticket_routing(
    *,
    text: str,
    selected_scope: str | None,
    user_home_hostel: str | None,
    category_override: str | None = None,
    urgency_override: SeverityLevel | None = None,
    custom_title: str | None = None,
    sub_location_hint: str | None = None,
    enforce_student_block_lock: bool = False,
    student_role: str = "student",
) -> RoutingDecision:
    """Resolve category, urgency, exact scope, assigned owner, SLA, and title under the routing law."""
    cat, dept, urg, base_title, matched = classify_domain_text(text)
    if category_override and category_override in DEPARTMENT_ROUTING:
        # Never let external LLM override strong mess_food or transport keywords to general/sanitation
        if not (
            (cat == "mess_food" and category_override in ("general_inquiry", "sanitation", "plumbing"))
            or (cat == "transport" and category_override in ("general_inquiry", "network", "electrical"))
        ):
            cat = category_override
            dept, base_title = DEPARTMENT_ROUTING[cat]
            matched = True
    if urgency_override:
        # Preserve critical safety escalation even if an external vision model picks low
        if is_safety_emergency(text):
            urg = "critical"
        else:
            urg = urgency_override

    home = normalize_scope_label(user_home_hostel) or "Hostel-A"
    sel_norm = normalize_scope_label(selected_scope) or home
    mentioned_hostels = extract_mentioned_hostels(text)
    foreign_hostels = [h for h in mentioned_hostels if h != home]
    emergency = is_safety_emergency(text)
    override_reason: str | None = None
    escalated = False
    escalated_cross_block = False

    if enforce_student_block_lock:
        if student_role != "student":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "role_cannot_file_ticket",
                    "message": "Only students may file complaints.",
                },
            )
        if sel_norm in HOSTEL_BLOCKS and sel_norm != home:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "cross_hostel_forbidden",
                    "message": (
                        f"You are registered in {home}. You may only submit hostel complaints for "
                        f"{home}, Central-Mess, or Campus-Common (Academic/Library/Transport)."
                    ),
                },
            )
        # Rule R4/R10/R16: Foreign hostel spoofed in text/audio/note
        if foreign_hostels and not (cat == "mess_food" and _mentions_mess_area(text)):
            if emergency:
                # Genuine life-safety emergency -> Admin critical escalation (NOT silently dropped into another hostel queue)
                resolved_scope = "Campus-Common"
                urg = "critical"
                escalated = True
                escalated_cross_block = True
                override_reason = (
                    f"Cross-block safety emergency detected ({', '.join(foreign_hostels)}); "
                    f"escalated directly to Admin Campus Desk with critical priority."
                )
            else:
                target = foreign_hostels[0]
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail={
                        "code": "cross_hostel_forbidden",
                        "message": (
                            f"Detected location {target} differs from your registered block ({home}). "
                            f"Cross-block hostel issues must be reported by a {target} resident."
                        ),
                    },
                )
        elif cat == "mess_food" or sel_norm == "Central-Mess":
            if sel_norm == "Central-Mess" and foreign_hostels:
                # Handled above unless mess keyword present
                pass
            resolved_scope = "Central-Mess"
            if sel_norm != "Central-Mess":
                override_reason = (
                    "Auto-routed to Central-Mess (food & dining issues are handled campus-wide by Prof. Meera Iyer)."
                )
        elif sel_norm == "Campus-Common":
            resolved_scope = "Campus-Common"
        elif _mentions_shared_common_area(text) and home not in mentioned_hostels and "biometric" not in text.lower():
            resolved_scope = "Campus-Common"
            override_reason = (
                "Auto-routed to Campus-Common (Academic, Library, Lab & Transport issues are handled by KL Campus Admin)."
            )
        else:
            resolved_scope = home
    else:
        if cat == "mess_food":
            resolved_scope = "Central-Mess"
            if sel_norm != "Central-Mess":
                override_reason = f"Mess/food complaint routed automatically to Central-Mess (overrode {sel_norm})"
        elif mentioned_hostels:
            resolved_scope = mentioned_hostels[0]
            if resolved_scope != sel_norm:
                override_reason = f"Detected location '{resolved_scope}' in complaint text (overrode {sel_norm})"
        elif _mentions_shared_common_area(text):
            resolved_scope = "Campus-Common"
        else:
            resolved_scope = sel_norm

    if resolved_scope not in SCOPE_HANDLER_MAP:
        resolved_scope = "Campus-Common"

    warden_id, handler_email, handler_name = SCOPE_HANDLER_MAP[resolved_scope]
    sub_loc = sub_location_hint or extract_sub_location(text)
    loc_detail = f"{resolved_scope} · {sub_loc}" if sub_loc else resolved_scope

    if custom_title and custom_title.strip():
        clean_t = custom_title.strip()
        for other in HOSTEL_BLOCKS:
            if other != resolved_scope and other in clean_t:
                clean_t = clean_t.replace(other, resolved_scope)
        title = clean_t
    else:
        title = build_clean_title(
            category=cat,
            base_title=base_title,
            resolved_scope=resolved_scope,
            sub_location=sub_loc,
            raw_text=text,
        )

    sla_hours = SLA_HOURS_BY_URGENCY[urg]
    sla_due_at = (datetime.now(timezone.utc) + timedelta(hours=sla_hours)).isoformat()

    return RoutingDecision(
        category=cat,
        department=dept,
        urgency=urg,
        resolved_scope=resolved_scope,
        location_detail=loc_detail,
        assigned_warden=warden_id,
        assigned_handler_email=handler_email,
        assigned_handler=handler_name,
        location_override_reason=override_reason,
        title=title,
        sla_hours=sla_hours,
        sla_due_at=sla_due_at,
        matched_domain_rule=matched,
        escalated=escalated,
        escalated_cross_block=escalated_cross_block,
    )
