"""MongoDB Atlas primary persistence + explicit test-only SQLite fallback for Module 1."""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import uuid
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from pymongo import ASCENDING, DESCENDING

from module_1.backend.routing import SCOPE_HANDLER_MAP
from module_1.backend.schemas import (
    CircularItem,
    ConfidenceLevel,
    SeverityLevel,
    TicketEventRecord,
    TicketRecord,
    TicketStatus,
)
from module_jwt.db import StorageBackend, get_mongo_db, get_storage_backend, list_all_users
from shared.auth import AuthenticatedUser
from shared.config import CIRCULARS_JSON_PATH, ROOT_DIR, load_root_env

load_root_env()

logger = logging.getLogger("campus_helpdesk.m1.db")

CIRCULARS_FIXTURE_PATH = CIRCULARS_JSON_PATH

# Legacy prototype tickets (including invalid cross-hostel test debris TKT-9780EF)
_LEGACY_TICKET_IDS = (
    "TKT-2026-1001",
    "TKT-2026-1002",
    "TKT-2026-1003",
    "TKT-2026-E9DCDD",
    "TKT-2026-D93B74",
    "TKT-2026-5CBACD",
    "TKT-9780EF",
)
_LEGACY_CIRCULAR_IDS = ("HC-2026-04", "FM-2026-07", "TR-2026-03", "IT-2026-05", "MED-2026-01", "HC-2026-09")


def _get_m1_fallback_db_path() -> Path:
    raw = os.getenv("M1_FALLBACK_DB_PATH", "module_1/data/m1_fallback.db")
    path = Path(raw)
    if not path.is_absolute():
        path = ROOT_DIR / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def get_upload_dir() -> Path:
    raw = os.getenv("UPLOAD_DIR", "module_1/data/uploads")
    path = Path(raw)
    if not path.is_absolute():
        path = ROOT_DIR / path
    path.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def _sqlite_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(_get_m1_fallback_db_path()), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _build_seed_tickets() -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc)
    return [
        {
            "ticket_id": "TKT-1024",
            "title": "RO Water Purifier Malfunction — Hostel-B · Wing 2 Pantry",
            "department": "Water Works & RO Maintenance",
            "category": "water_supply",
            "urgency": "high",
            "status": "in_progress",
            "owner_id": "stu-lokesh-01",
            "owner_name": "Lokesh Makka",
            "owner_hostel": "Hostel-B",
            "hostel_block": "Hostel-B",
            "assigned_scope": "Hostel-B",
            "location_detail": "Hostel-B · Wing 2 Pantry",
            "location_override_reason": None,
            "assigned_warden": "war-sharma-b",
            "assigned_handler": "Dr. R. K. Sharma (Hostel-B Warden)",
            "assigned_technician": "RO Technician Team-B",
            "summary": "RO drinking water purifier on Hostel-B Wing 2 pantry has low pressure and no cooling.",
            "transcript": "Water purifier not working in Hostel-B Wing 2 pantry.",
            "source_modality": "seed",
            "provider_used": "seeded",
            "provider_error": None,
            "confidence": "high",
            "needs_review": False,
            "sla_hours": 6,
            "sla_due_at": (now + timedelta(hours=4)).isoformat(),
            "media_preview_b64": None,
            "media_metadata": {"seeded": True},
            "created_at": (now - timedelta(hours=2)).isoformat(),
            "updated_at": (now - timedelta(minutes=35)).isoformat(),
        },
        {
            "ticket_id": "TKT-1023",
            "title": "Plumbing / Washroom Pipe Leak — Hostel-B · Room 214",
            "department": "Plumbing & Water Works",
            "category": "plumbing",
            "urgency": "high",
            "status": "assigned",
            "owner_id": "stu-lokesh-01",
            "owner_name": "Lokesh Makka",
            "owner_hostel": "Hostel-B",
            "hostel_block": "Hostel-B",
            "assigned_scope": "Hostel-B",
            "location_detail": "Hostel-B · Room 214",
            "location_override_reason": None,
            "assigned_warden": "war-sharma-b",
            "assigned_handler": "Dr. R. K. Sharma (Hostel-B Warden)",
            "assigned_technician": "Plumber Ramesh",
            "summary": "Bathroom tap spindle leaking steadily inside Hostel-B Room 214.",
            "transcript": "Bathroom tap leakage in Hostel-B Room 214.",
            "source_modality": "seed",
            "provider_used": "seeded",
            "provider_error": None,
            "confidence": "high",
            "needs_review": False,
            "sla_hours": 6,
            "sla_due_at": (now + timedelta(hours=5)).isoformat(),
            "media_preview_b64": None,
            "media_metadata": {"seeded": True},
            "created_at": (now - timedelta(days=1)).isoformat(),
            "updated_at": (now - timedelta(hours=18)).isoformat(),
        },
        {
            "ticket_id": "TKT-1021",
            "title": "Wi-Fi / LAN Connectivity Issue — Campus-Common · Academic Block",
            "department": "Network & IT Services",
            "category": "network",
            "urgency": "medium",
            "status": "resolved",
            "owner_id": "stu-lokesh-01",
            "owner_name": "Lokesh Makka",
            "owner_hostel": "Hostel-B",
            "hostel_block": "Campus-Common",
            "assigned_scope": "Campus-Common",
            "location_detail": "Campus-Common · Academic Block",
            "location_override_reason": "Detected Academic Block in complaint (routed to Admin Campus Desk)",
            "assigned_warden": "adm-ops-01",
            "assigned_handler": "KL Campus Admin (Campus Desk)",
            "assigned_technician": "CNSC NetOps",
            "summary": "Campus-Secure Wi-Fi authentication drop in Academic Block 2nd floor seminar room. [Resolved: Access point rebooted and channel reset.]",
            "transcript": "Wi-Fi connection drops in Academic Block.",
            "source_modality": "seed",
            "provider_used": "seeded",
            "provider_error": None,
            "confidence": "high",
            "needs_review": False,
            "sla_hours": 24,
            "sla_due_at": (now - timedelta(days=1)).isoformat(),
            "rating": 5,
            "feedback": "Wi-Fi speed restored quickly after AP reboot.",
            "media_preview_b64": None,
            "media_metadata": {"seeded": True},
            "created_at": (now - timedelta(days=3)).isoformat(),
            "updated_at": (now - timedelta(days=2)).isoformat(),
        },
        {
            "ticket_id": "TKT-1025",
            "title": "Electrical Power / Fixture Issue — Hostel-A · Floor 2",
            "department": "Electrical Maintenance",
            "category": "electrical",
            "urgency": "high",
            "status": "open",
            "owner_id": "stu-ananya-a",
            "owner_name": "Ananya Rao",
            "owner_hostel": "Hostel-A",
            "hostel_block": "Hostel-A",
            "assigned_scope": "Hostel-A",
            "location_detail": "Hostel-A · Floor 2",
            "location_override_reason": None,
            "assigned_warden": "war-anitha-a",
            "assigned_handler": "Dr. Anitha Rao (Hostel-A Warden)",
            "assigned_technician": None,
            "summary": "Corridor LED tube outside Room 108 flickers and switchboard buzzes.",
            "transcript": "Corridor light flickering in Hostel-A Floor 2 near Room 108.",
            "source_modality": "seed",
            "provider_used": "seeded",
            "provider_error": None,
            "confidence": "high",
            "needs_review": False,
            "sla_hours": 6,
            "sla_due_at": (now + timedelta(hours=4)).isoformat(),
            "media_preview_b64": None,
            "media_metadata": {"seeded": True},
            "created_at": (now - timedelta(hours=3)).isoformat(),
            "updated_at": (now - timedelta(hours=3)).isoformat(),
        },
        {
            "ticket_id": "TKT-1026",
            "title": "Central Mess Food / Hygiene Report — Central-Mess · Dining Hall",
            "department": "Mess & Dining Committee",
            "category": "mess_food",
            "urgency": "high",
            "status": "in_progress",
            "owner_id": "stu-rohan-c",
            "owner_name": "Rohan Kulkarni",
            "owner_hostel": "Hostel-C",
            "hostel_block": "Central-Mess",
            "assigned_scope": "Central-Mess",
            "location_detail": "Central-Mess · Dining Hall",
            "location_override_reason": "Mess food issue routed to Central Mess Warden (overrode Hostel-C)",
            "assigned_warden": "war-meera-mess",
            "assigned_handler": "Prof. Meera Iyer (Central Mess Warden)",
            "assigned_technician": "Mess Inspection Officer",
            "summary": "Dinner sambar tasted sour at Central Mess counter 2; sample retained for inspection.",
            "transcript": "Dinner sambar in Central Mess tasted sour tonight.",
            "source_modality": "seed",
            "provider_used": "seeded",
            "provider_error": None,
            "confidence": "high",
            "needs_review": False,
            "sla_hours": 6,
            "sla_due_at": (now + timedelta(hours=3)).isoformat(),
            "media_preview_b64": None,
            "media_metadata": {"seeded": True},
            "created_at": (now - timedelta(hours=5)).isoformat(),
            "updated_at": (now - timedelta(hours=1)).isoformat(),
        },
        {
            "ticket_id": "TKT-1027",
            "title": "Room Furniture / Door Lock Repair — Hostel-C · Room 305",
            "department": "Carpentry & Civil Works",
            "category": "carpentry",
            "urgency": "medium",
            "status": "open",
            "owner_id": "stu-rohan-c",
            "owner_name": "Rohan Kulkarni",
            "owner_hostel": "Hostel-C",
            "hostel_block": "Hostel-C",
            "assigned_scope": "Hostel-C",
            "location_detail": "Hostel-C · Room 305",
            "location_override_reason": None,
            "assigned_warden": "war-karthik-c",
            "assigned_handler": "Dr. Karthik Nair (Hostel-C Warden)",
            "assigned_technician": None,
            "summary": "Wooden entrance door mortise latch sticks in Hostel-C Room 305.",
            "transcript": "Room 305 door lock jammed in Hostel-C.",
            "source_modality": "seed",
            "provider_used": "seeded",
            "provider_error": None,
            "confidence": "high",
            "needs_review": False,
            "sla_hours": 24,
            "sla_due_at": (now + timedelta(hours=18)).isoformat(),
            "media_preview_b64": None,
            "media_metadata": {"seeded": True},
            "created_at": (now - timedelta(hours=6)).isoformat(),
            "updated_at": (now - timedelta(hours=6)).isoformat(),
        },
        {
            "ticket_id": "TKT-1028",
            "title": "Electrical Power / Fixture Issue — Campus-Common · Central Library",
            "department": "Electrical Maintenance",
            "category": "electrical",
            "urgency": "medium",
            "status": "open",
            "owner_id": "stu-ananya-a",
            "owner_name": "Ananya Rao",
            "owner_hostel": "Hostel-A",
            "hostel_block": "Campus-Common",
            "assigned_scope": "Campus-Common",
            "location_detail": "Campus-Common · Central Library",
            "location_override_reason": "Detected Central Library in complaint (routed to Admin Campus Desk)",
            "assigned_warden": "adm-ops-01",
            "assigned_handler": "KL Campus Admin (Campus Desk)",
            "assigned_technician": None,
            "summary": "AC unit in Central Library 3rd floor reading bay blowing warm air.",
            "transcript": "AC not cooling in Central Library reading hall.",
            "source_modality": "seed",
            "provider_used": "seeded",
            "provider_error": None,
            "confidence": "high",
            "needs_review": False,
            "sla_hours": 24,
            "sla_due_at": (now + timedelta(hours=20)).isoformat(),
            "media_preview_b64": None,
            "media_metadata": {"seeded": True},
            "created_at": (now - timedelta(hours=4)).isoformat(),
            "updated_at": (now - timedelta(hours=4)).isoformat(),
        },
        {
            "ticket_id": "TKT-1029",
            "title": "Hostel Housekeeping & Sanitation — Hostel-A · Wing 1 Courtyard",
            "department": "Hostel Housekeeping & Sanitation",
            "category": "sanitation",
            "urgency": "medium",
            "status": "closed",
            "owner_id": "stu-ananya-a",
            "owner_name": "Ananya Rao",
            "owner_hostel": "Hostel-A",
            "hostel_block": "Hostel-A",
            "assigned_scope": "Hostel-A",
            "location_detail": "Hostel-A · Wing 1 Courtyard",
            "location_override_reason": None,
            "assigned_warden": "war-anitha-a",
            "assigned_handler": "Dr. Anitha Rao (Hostel-A Warden)",
            "assigned_technician": "Housekeeping Crew-A",
            "summary": "Overflowing waste bins and mosquito breeding cleared behind Hostel-A Wing 1.",
            "transcript": "Overflowing garbage bins behind Hostel-A wing 1.",
            "source_modality": "seed",
            "provider_used": "seeded",
            "provider_error": None,
            "confidence": "high",
            "needs_review": False,
            "sla_hours": 24,
            "sla_due_at": (now - timedelta(days=3)).isoformat(),
            "rating": 5,
            "feedback": "Cleared and fogged the same evening.",
            "media_preview_b64": None,
            "media_metadata": {"seeded": True},
            "created_at": (now - timedelta(days=4)).isoformat(),
            "updated_at": (now - timedelta(days=3)).isoformat(),
        },
        {
            "ticket_id": "TKT-1030",
            "title": "Central Mess Breakfast Quality — Central-Mess · Dining Hall 1",
            "department": "Mess & Dining Committee",
            "category": "mess_food",
            "urgency": "medium",
            "status": "resolved",
            "owner_id": "stu-lokesh-01",
            "owner_name": "Lokesh Makka",
            "owner_hostel": "Hostel-B",
            "hostel_block": "Central-Mess",
            "assigned_scope": "Central-Mess",
            "location_detail": "Central-Mess · Dining Hall 1",
            "location_override_reason": "Mess food issue routed to Central Mess Warden (overrode Hostel-B)",
            "assigned_warden": "war-meera-mess",
            "assigned_handler": "Prof. Meera Iyer (Central Mess Warden)",
            "assigned_technician": "Kitchen Hygiene Supervisor",
            "summary": "Morning idli counter batter temperature checked and fresh batch served within 25 minutes.",
            "transcript": "Breakfast idli was cold in Central Mess counter 1.",
            "source_modality": "seed",
            "provider_used": "seeded",
            "provider_error": None,
            "confidence": "high",
            "needs_review": False,
            "sla_hours": 6,
            "sla_due_at": (now - timedelta(days=1)).isoformat(),
            "rating": 4,
            "feedback": "Fresh hot batch replaced quickly.",
            "media_preview_b64": None,
            "media_metadata": {"seeded": True},
            "created_at": (now - timedelta(days=2)).isoformat(),
            "updated_at": (now - timedelta(days=1)).isoformat(),
        },
        {
            "ticket_id": "TKT-1031",
            "title": "Plumbing / Washroom Pipe Leak — Hostel-C · Floor 2 East",
            "department": "Plumbing & Water Works",
            "category": "plumbing",
            "urgency": "high",
            "status": "in_progress",
            "owner_id": "stu-rohan-c",
            "owner_name": "Rohan Kulkarni",
            "owner_hostel": "Hostel-C",
            "hostel_block": "Hostel-C",
            "assigned_scope": "Hostel-C",
            "location_detail": "Hostel-C · Floor 2 East",
            "location_override_reason": None,
            "assigned_warden": "war-karthik-c",
            "assigned_handler": "Dr. Karthik Nair (Hostel-C Warden)",
            "assigned_technician": "Plumber Desk-C",
            "summary": "Shower drain choked with standing water on Hostel-C Floor 2 East washroom.",
            "transcript": "Washroom shower drain clogged in Hostel-C floor 2.",
            "source_modality": "seed",
            "provider_used": "seeded",
            "provider_error": None,
            "confidence": "high",
            "needs_review": False,
            "sla_hours": 6,
            "sla_due_at": (now + timedelta(hours=3)).isoformat(),
            "rating": None,
            "feedback": None,
            "media_preview_b64": None,
            "media_metadata": {"seeded": True},
            "created_at": (now - timedelta(days=5)).isoformat(),
            "updated_at": (now - timedelta(days=1)).isoformat(),
        },
    ]


def _load_circular_fixtures() -> list[dict[str, Any]]:
    with CIRCULARS_FIXTURE_PATH.open("r", encoding="utf-8") as fh:
        items = json.load(fh)
        for item in items:
            item.setdefault("target_scope", "All")
        return items


def init_m1_db() -> StorageBackend:
    """Initialize tickets, ticket_events, and circulars collections/tables."""
    backend = get_storage_backend()
    now = datetime.now(timezone.utc).isoformat()
    circular_seeds = _load_circular_fixtures()
    seed_tickets = _build_seed_tickets()

    if backend == "mongodb":
        db = get_mongo_db()
        tickets = db["tickets"]
        events = db["ticket_events"]
        circulars = db["circulars"]

        tickets.create_index([("ticket_id", ASCENDING)], unique=True)
        tickets.create_index([("owner_id", ASCENDING)])
        tickets.create_index([("assigned_scope", ASCENDING)])
        tickets.create_index([("status", ASCENDING)])
        tickets.create_index([("created_at", DESCENDING)])
        events.create_index([("ticket_id", ASCENDING), ("timestamp", DESCENDING)])
        circulars.create_index([("id", ASCENDING)], unique=True)

        tickets.delete_many({"ticket_id": {"$in": list(_LEGACY_TICKET_IDS)}})
        events.delete_many({"ticket_id": {"$in": list(_LEGACY_TICKET_IDS)}})
        circulars.delete_many({"id": {"$in": list(_LEGACY_CIRCULAR_IDS)}})
        for doc in circular_seeds:
            circulars.update_one({"id": doc["id"]}, {"$setOnInsert": doc}, upsert=True)

        seed_demo_tickets = os.getenv("SEED_DEMO_TICKETS", "false").lower() in ("1", "true", "yes")
        if seed_demo_tickets and tickets.count_documents({}) == 0:
            for item in seed_tickets:
                tickets.insert_one(dict(item))
                events.insert_one(
                    {
                        "event_id": f"EVT-{uuid.uuid4().hex[:8].upper()}",
                        "ticket_id": item["ticket_id"],
                        "actor_id": item["owner_id"],
                        "actor_role": "student",
                        "event_type": "ticket_created",
                        "details": {
                            "category": item["category"],
                            "urgency": item["urgency"],
                            "assigned_scope": item["assigned_scope"],
                            "assigned_handler": item["assigned_handler"],
                        },
                        "timestamp": item["created_at"],
                    }
                )
        return backend

    with _sqlite_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                department TEXT NOT NULL,
                category TEXT NOT NULL,
                urgency TEXT NOT NULL CHECK(urgency IN ('low', 'medium', 'high', 'critical')),
                status TEXT NOT NULL CHECK(status IN ('open', 'assigned', 'in_progress', 'resolved', 'escalated', 'reopened', 'cancelled', 'closed')),
                owner_id TEXT NOT NULL,
                owner_name TEXT NOT NULL,
                owner_hostel TEXT,
                hostel_block TEXT,
                assigned_scope TEXT NOT NULL DEFAULT 'Hostel-B',
                location_detail TEXT,
                location_override_reason TEXT,
                assigned_warden TEXT,
                assigned_handler TEXT,
                assigned_technician TEXT,
                summary TEXT NOT NULL,
                transcript TEXT,
                source_modality TEXT NOT NULL DEFAULT 'text',
                provider_used TEXT NOT NULL DEFAULT 'gemini',
                provider_error TEXT,
                confidence TEXT NOT NULL DEFAULT 'high',
                needs_review INTEGER NOT NULL DEFAULT 0,
                sla_hours INTEGER NOT NULL DEFAULT 24,
                sla_due_at TEXT,
                media_preview_b64 TEXT,
                rating INTEGER,
                feedback TEXT,
                attachment_relpath TEXT,
                attachment_mime TEXT,
                media_metadata_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        tkt_cols = {r["name"] for r in conn.execute("PRAGMA table_info(tickets)").fetchall()}
        for col_name, col_sql in (
            ("owner_hostel", "TEXT"),
            ("owner_name", "TEXT NOT NULL DEFAULT ''"),
            ("hostel_block", "TEXT"),
            ("assigned_warden", "TEXT"),
            ("assigned_handler", "TEXT"),
            ("assigned_scope", "TEXT NOT NULL DEFAULT 'Hostel-B'"),
            ("location_detail", "TEXT"),
            ("location_override_reason", "TEXT"),
            ("location_override_used", "INTEGER NOT NULL DEFAULT 0"),
            ("detected_text_block", "TEXT"),
            ("final_routed_block", "TEXT"),
            ("assigned_technician", "TEXT"),
            ("transcript", "TEXT"),
            ("source_modality", "TEXT NOT NULL DEFAULT 'text'"),
            ("provider_used", "TEXT NOT NULL DEFAULT 'gemini'"),
            ("provider_error", "TEXT"),
            ("confidence", "TEXT NOT NULL DEFAULT 'high'"),
            ("needs_review", "INTEGER NOT NULL DEFAULT 0"),
            ("sla_hours", "INTEGER NOT NULL DEFAULT 24"),
            ("sla_due_at", "TEXT"),
            ("media_preview_b64", "TEXT"),
            ("rating", "INTEGER"),
            ("feedback", "TEXT"),
            ("attachment_relpath", "TEXT"),
            ("attachment_mime", "TEXT"),
            ("escalated", "INTEGER NOT NULL DEFAULT 0"),
            ("escalated_cross_block", "INTEGER NOT NULL DEFAULT 0"),
            ("reopen_count", "INTEGER NOT NULL DEFAULT 0"),
            ("possible_duplicate_of", "TEXT"),
            ("resolved_at", "TEXT"),
        ):
            if col_name not in tkt_cols:
                conn.execute(f"ALTER TABLE tickets ADD COLUMN {col_name} {col_sql}")
        # Migrate legacy operator-assigned rows to Admin Campus Desk
        conn.execute(
            "UPDATE tickets SET assigned_warden = 'adm-ops-01', assigned_handler = 'KL Campus Admin (Campus Desk)' WHERE assigned_warden = 'opr-suresh-01'"
        )
        # Rebuild legacy SQLite tickets table if status CHECK constraint lacks 'reopened' / 'cancelled'
        tbl_row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='tickets'"
        ).fetchone()
        tbl_sql = (tbl_row["sql"] if tbl_row else "") or ""
        if tbl_sql and ("'cancelled'" not in tbl_sql or "'reopened'" not in tbl_sql):
            existing_cols = [r["name"] for r in conn.execute("PRAGMA table_info(tickets)").fetchall()]
            col_list = ", ".join(existing_cols)
            conn.execute("ALTER TABLE tickets RENAME TO tickets_old_mig")
            conn.execute(
                """
                CREATE TABLE tickets (
                    ticket_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    department TEXT NOT NULL,
                    category TEXT NOT NULL,
                    urgency TEXT NOT NULL CHECK(urgency IN ('low', 'medium', 'high', 'critical')),
                    status TEXT NOT NULL CHECK(status IN ('open', 'assigned', 'in_progress', 'resolved', 'escalated', 'reopened', 'cancelled', 'closed')),
                    owner_id TEXT NOT NULL,
                    owner_name TEXT NOT NULL,
                    owner_hostel TEXT,
                    hostel_block TEXT,
                    assigned_scope TEXT NOT NULL DEFAULT 'Hostel-B',
                    location_detail TEXT,
                    location_override_reason TEXT,
                    assigned_warden TEXT,
                    assigned_handler TEXT,
                    assigned_technician TEXT,
                    summary TEXT NOT NULL,
                    transcript TEXT,
                    source_modality TEXT NOT NULL DEFAULT 'text',
                    provider_used TEXT NOT NULL DEFAULT 'gemini',
                    provider_error TEXT,
                    confidence TEXT NOT NULL DEFAULT 'high',
                    needs_review INTEGER NOT NULL DEFAULT 0,
                    sla_hours INTEGER NOT NULL DEFAULT 24,
                    sla_due_at TEXT,
                    media_preview_b64 TEXT,
                    rating INTEGER,
                    feedback TEXT,
                    attachment_relpath TEXT,
                    attachment_mime TEXT,
                    media_metadata_json TEXT NOT NULL DEFAULT '{}',
                    escalated INTEGER NOT NULL DEFAULT 0,
                    escalated_cross_block INTEGER NOT NULL DEFAULT 0,
                    reopen_count INTEGER NOT NULL DEFAULT 0,
                    possible_duplicate_of TEXT,
                    resolved_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(f"INSERT INTO tickets ({col_list}) SELECT {col_list} FROM tickets_old_mig")
            conn.execute("DROP TABLE tickets_old_mig")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ticket_events (
                event_id TEXT PRIMARY KEY,
                ticket_id TEXT NOT NULL,
                actor_id TEXT NOT NULL,
                actor_role TEXT NOT NULL,
                event_type TEXT NOT NULL,
                details_json TEXT NOT NULL DEFAULT '{}',
                timestamp TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS circulars (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                source TEXT NOT NULL,
                category TEXT NOT NULL,
                target_scope TEXT NOT NULL DEFAULT 'All',
                keywords_json TEXT NOT NULL,
                content TEXT NOT NULL,
                updated_at TEXT
            )
            """
        )
        cir_cols = {r["name"] for r in conn.execute("PRAGMA table_info(circulars)").fetchall()}
        for col_name, col_sql in (
            ("target_scope", "TEXT NOT NULL DEFAULT 'All'"),
            ("updated_at", "TEXT"),
        ):
            if col_name not in cir_cols:
                conn.execute(f"ALTER TABLE circulars ADD COLUMN {col_name} {col_sql}")

        placeholders_c = ",".join("?" for _ in _LEGACY_CIRCULAR_IDS)
        conn.execute(f"DELETE FROM circulars WHERE id IN ({placeholders_c})", _LEGACY_CIRCULAR_IDS)
        for doc in circular_seeds:
            conn.execute(
                """
                INSERT OR IGNORE INTO circulars (id, title, source, category, target_scope, keywords_json, content, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc["id"],
                    doc["title"],
                    doc["source"],
                    doc["category"],
                    doc.get("target_scope", "All"),
                    json.dumps(doc.get("keywords", [])),
                    doc["content"],
                    now,
                ),
            )

        placeholders_t = ",".join("?" for _ in _LEGACY_TICKET_IDS)
        conn.execute(f"DELETE FROM tickets WHERE ticket_id IN ({placeholders_t})", _LEGACY_TICKET_IDS)
        conn.execute(f"DELETE FROM ticket_events WHERE ticket_id IN ({placeholders_t})", _LEGACY_TICKET_IDS)

        seed_demo_tickets_sq = os.getenv("SEED_DEMO_TICKETS", "false").lower() in ("1", "true", "yes")
        cnt_t = conn.execute("SELECT COUNT(*) AS cnt FROM tickets").fetchone()
        has_new_seed = conn.execute("SELECT COUNT(*) AS cnt FROM tickets WHERE ticket_id = 'TKT-1024'").fetchone()
        if seed_demo_tickets_sq and ((cnt_t and int(cnt_t["cnt"]) == 0) or (has_new_seed and int(has_new_seed["cnt"]) == 0)):
            for item in seed_tickets:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO tickets (
                        ticket_id, title, department, category, urgency, status,
                        owner_id, owner_name, owner_hostel, hostel_block, assigned_scope,
                        location_detail, location_override_reason, assigned_warden,
                        assigned_handler, assigned_technician, summary, transcript,
                        source_modality, provider_used, provider_error, confidence,
                        needs_review, sla_hours, sla_due_at, media_preview_b64,
                        rating, feedback, media_metadata_json, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["ticket_id"],
                        item["title"],
                        item["department"],
                        item["category"],
                        item["urgency"],
                        item["status"],
                        item["owner_id"],
                        item["owner_name"],
                        item["owner_hostel"],
                        item["hostel_block"],
                        item["assigned_scope"],
                        item["location_detail"],
                        item["location_override_reason"],
                        item["assigned_warden"],
                        item["assigned_handler"],
                        item["assigned_technician"],
                        item["summary"],
                        item["transcript"],
                        item["source_modality"],
                        item["provider_used"],
                        item["provider_error"],
                        item["confidence"],
                        1 if item["needs_review"] else 0,
                        item["sla_hours"],
                        item["sla_due_at"],
                        item["media_preview_b64"],
                        item.get("rating"),
                        item.get("feedback"),
                        json.dumps(item["media_metadata"]),
                        item["created_at"],
                        item["updated_at"],
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO ticket_events (event_id, ticket_id, actor_id, actor_role, event_type, details_json, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f"EVT-{uuid.uuid4().hex[:8].upper()}",
                        item["ticket_id"],
                        item["owner_id"],
                        "student",
                        "ticket_created",
                        json.dumps(
                            {
                                "category": item["category"],
                                "urgency": item["urgency"],
                                "assigned_scope": item["assigned_scope"],
                            }
                        ),
                        item["created_at"],
                    ),
                )
    return backend


def _compute_overdue(status_val: str, sla_due_at: str | None) -> bool:
    if status_val in ("resolved", "closed", "cancelled") or not sla_due_at:
        return False
    try:
        due = datetime.fromisoformat(sla_due_at.replace("Z", "+00:00"))
        return datetime.now(timezone.utc) > due
    except Exception:
        return False


def _doc_to_ticket(doc: dict[str, Any] | sqlite3.Row) -> TicketRecord:
    d = dict(doc)
    d.pop("_id", None)
    if "media_metadata_json" in d:
        d["media_metadata"] = json.loads(d.pop("media_metadata_json") or "{}")
    d["needs_review"] = bool(d.get("needs_review", False))
    d["escalated"] = bool(d.get("escalated", False))
    d["escalated_cross_block"] = bool(d.get("escalated_cross_block", False))
    d["location_override_used"] = bool(d.get("location_override_used", False))
    d["reopen_count"] = int(d.get("reopen_count") or 0)
    if not d.get("assigned_scope"):
        d["assigned_scope"] = d.get("hostel_block") or "Hostel-A"
    if not d.get("final_routed_block"):
        d["final_routed_block"] = d.get("assigned_scope")
    d["is_overdue"] = _compute_overdue(str(d.get("status", "open")), d.get("sla_due_at"))
    return TicketRecord(**d)


def _doc_to_event(doc: dict[str, Any] | sqlite3.Row) -> TicketEventRecord:
    d = dict(doc)
    d.pop("_id", None)
    if "details_json" in d:
        d["details"] = json.loads(d.pop("details_json") or "{}")
    return TicketEventRecord(**d)


def append_ticket_event(
    *,
    ticket_id: str,
    actor_id: str,
    actor_role: str,
    event_type: str,
    details: dict[str, Any],
) -> TicketEventRecord:
    backend = init_m1_db()
    now = datetime.now(timezone.utc).isoformat()
    evt = {
        "event_id": f"EVT-{uuid.uuid4().hex[:8].upper()}",
        "ticket_id": ticket_id,
        "actor_id": actor_id,
        "actor_role": actor_role,
        "event_type": event_type,
        "details": details,
        "timestamp": now,
    }
    if backend == "mongodb":
        get_mongo_db()["ticket_events"].insert_one(dict(evt))
        return TicketEventRecord(**evt)

    with _sqlite_conn() as conn:
        conn.execute(
            """
            INSERT INTO ticket_events (event_id, ticket_id, actor_id, actor_role, event_type, details_json, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                evt["event_id"],
                ticket_id,
                actor_id,
                actor_role,
                event_type,
                json.dumps(details),
                now,
            ),
        )
    return TicketEventRecord(**evt)


def create_ticket(
    *,
    title: str,
    department: str,
    category: str,
    urgency: SeverityLevel,
    owner_id: str,
    owner_name: str,
    owner_hostel: str | None,
    assigned_scope: str,
    location_detail: str,
    location_override_reason: str | None,
    location_override_used: bool = False,
    detected_text_block: str | None = None,
    final_routed_block: str | None = None,
    assigned_warden: str,
    assigned_handler: str,
    summary: str,
    transcript: str | None = None,
    source_modality: str = "text",
    provider_used: str = "gemini",
    provider_error: str | None = None,
    confidence: ConfidenceLevel = "high",
    needs_review: bool = False,
    sla_hours: int = 24,
    sla_due_at: str | None = None,
    escalated: bool = False,
    escalated_cross_block: bool = False,
    possible_duplicate_of: str | None = None,
    attachment_relpath: str | None = None,
    attachment_mime: str | None = None,
    media_preview_b64: str | None = None,
    media_metadata: dict[str, Any] | None = None,
) -> TicketRecord:
    backend = init_m1_db()
    now = datetime.now(timezone.utc).isoformat()
    ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
    status_value: TicketStatus = "escalated" if (urgency == "critical" and escalated) else "open"
    meta = media_metadata or {}

    doc = {
        "ticket_id": ticket_id,
        "title": title,
        "department": department,
        "category": category,
        "urgency": urgency,
        "status": status_value,
        "owner_id": owner_id,
        "owner_name": owner_name,
        "owner_hostel": owner_hostel,
        "hostel_block": assigned_scope,
        "assigned_scope": assigned_scope,
        "location_detail": location_detail,
        "location_override_reason": location_override_reason,
        "location_override_used": location_override_used,
        "detected_text_block": detected_text_block,
        "final_routed_block": final_routed_block or assigned_scope,
        "assigned_warden": assigned_warden,
        "assigned_handler": assigned_handler,
        "assigned_technician": None,
        "summary": summary,
        "transcript": transcript,
        "source_modality": source_modality,
        "provider_used": provider_used,
        "provider_error": provider_error,
        "confidence": confidence,
        "needs_review": needs_review,
        "sla_hours": sla_hours,
        "sla_due_at": sla_due_at,
        "escalated": escalated,
        "escalated_cross_block": escalated_cross_block,
        "reopen_count": 0,
        "possible_duplicate_of": possible_duplicate_of,
        "resolved_at": None,
        "rating": None,
        "feedback": None,
        "attachment_relpath": attachment_relpath,
        "attachment_mime": attachment_mime,
        "media_preview_b64": media_preview_b64,
        "media_metadata": meta,
        "created_at": now,
        "updated_at": now,
    }

    if backend == "mongodb":
        get_mongo_db()["tickets"].insert_one(dict(doc))
    else:
        with _sqlite_conn() as conn:
            conn.execute(
                """
                INSERT INTO tickets (
                    ticket_id, title, department, category, urgency, status,
                    owner_id, owner_name, owner_hostel, hostel_block, assigned_scope,
                    location_detail, location_override_reason, location_override_used,
                    detected_text_block, final_routed_block, assigned_warden,
                    assigned_handler, assigned_technician, summary, transcript,
                    source_modality, provider_used, provider_error, confidence,
                    needs_review, sla_hours, sla_due_at, escalated, escalated_cross_block,
                    reopen_count, possible_duplicate_of, media_preview_b64,
                    attachment_relpath, attachment_mime,
                    media_metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ticket_id,
                    title,
                    department,
                    category,
                    urgency,
                    status_value,
                    owner_id,
                    owner_name,
                    owner_hostel,
                    assigned_scope,
                    assigned_scope,
                    location_detail,
                    location_override_reason,
                    1 if location_override_used else 0,
                    detected_text_block,
                    final_routed_block or assigned_scope,
                    assigned_warden,
                    assigned_handler,
                    None,
                    summary,
                    transcript,
                    source_modality,
                    provider_used,
                    provider_error,
                    confidence,
                    1 if needs_review else 0,
                    sla_hours,
                    sla_due_at,
                    1 if escalated else 0,
                    1 if escalated_cross_block else 0,
                    0,
                    possible_duplicate_of,
                    media_preview_b64,
                    attachment_relpath,
                    attachment_mime,
                    json.dumps(meta),
                    now,
                    now,
                ),
            )

    append_ticket_event(
        ticket_id=ticket_id,
        actor_id=owner_id,
        actor_role="student",
        event_type="ticket_created",
        details={
            "category": category,
            "urgency": urgency,
            "assigned_scope": assigned_scope,
            "assigned_handler": assigned_handler,
            "provider_used": provider_used,
            "needs_review": needs_review,
            "location_override_reason": location_override_reason,
            "location_override_used": location_override_used,
            "detected_text_block": detected_text_block,
            "final_routed_block": final_routed_block or assigned_scope,
        },
    )
    if location_override_used:
        append_ticket_event(
            ticket_id=ticket_id,
            actor_id=owner_id,
            actor_role="student",
            event_type="location_override_confirmed",
            details={
                "detected_text_block": detected_text_block,
                "final_routed_block": final_routed_block or assigned_scope,
                "reason": location_override_reason,
            },
        )
    return _doc_to_ticket(doc)


def list_tickets_for_user(
    user: AuthenticatedUser,
    *,
    category: str | None = None,
    urgency: str | None = None,
    status_filter: str | None = None,
    scope_filter: str | None = None,
    needs_review: bool | None = None,
    search: str | None = None,
) -> list[TicketRecord]:
    """Server-side scoped ticket listing strictly respecting strict 3-role student/warden/admin isolation."""
    backend = init_m1_db()
    user_scope = user.assigned_scope or user.hostel_block

    if backend == "mongodb":
        query: dict[str, Any] = {}
        if user.role == "student":
            query["owner_id"] = user.user_id
        elif user.role == "warden":
            if user_scope == "Central-Mess":
                query["$or"] = [
                    {"assigned_scope": "Central-Mess"},
                    {"category": "mess_food"},
                ]
            else:
                query["assigned_scope"] = user_scope
                query["category"] = {"$ne": "mess_food"}

        if category and category != "all":
            query["category"] = category
        if urgency and urgency != "all":
            query["urgency"] = urgency
        if status_filter and status_filter != "all":
            query["status"] = status_filter
        if scope_filter and scope_filter != "all" and user.role == "admin":
            query["assigned_scope"] = scope_filter
        if needs_review is True:
            query["needs_review"] = True

        docs = get_mongo_db()["tickets"].find(query).sort(
            [("created_at", DESCENDING), ("ticket_id", DESCENDING)]
        )
        items = [_doc_to_ticket(d) for d in docs]
    else:
        clauses: list[str] = []
        params: list[Any] = []
        if user.role == "student":
            clauses.append("owner_id = ?")
            params.append(user.user_id)
        elif user.role == "warden":
            if user_scope == "Central-Mess":
                clauses.append("(assigned_scope = 'Central-Mess' OR category = 'mess_food')")
            else:
                clauses.append("assigned_scope = ? AND category != 'mess_food'")
                params.append(user_scope)

        if category and category != "all":
            clauses.append("category = ?")
            params.append(category)
        if urgency and urgency != "all":
            clauses.append("urgency = ?")
            params.append(urgency)
        if status_filter and status_filter != "all":
            clauses.append("status = ?")
            params.append(status_filter)
        if scope_filter and scope_filter != "all" and user.role == "admin":
            clauses.append("assigned_scope = ?")
            params.append(scope_filter)
        if needs_review is True:
            clauses.append("needs_review = 1")

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM tickets {where_sql} ORDER BY created_at DESC, ticket_id DESC"
        with _sqlite_conn() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
            items = [_doc_to_ticket(r) for r in rows]

    if search and search.strip():
        q = search.strip().lower()
        items = [
            t
            for t in items
            if q in t.ticket_id.lower()
            or q in t.title.lower()
            or q in t.summary.lower()
            or q in (t.location_detail or "").lower()
            or q in t.owner_name.lower()
        ]
    return items


def get_ticket(ticket_id: str) -> TicketRecord | None:
    backend = init_m1_db()
    if backend == "mongodb":
        doc = get_mongo_db()["tickets"].find_one({"ticket_id": ticket_id})
        return _doc_to_ticket(doc) if doc else None
    with _sqlite_conn() as conn:
        row = conn.execute("SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
        return _doc_to_ticket(row) if row else None


def update_ticket(
    ticket_id: str,
    *,
    actor_id: str,
    actor_role: str,
    new_status: TicketStatus | None = None,
    new_urgency: SeverityLevel | None = None,
    assigned_department: str | None = None,
    assigned_handler: str | None = None,
    assigned_technician: str | None = None,
    resolution_note: str | None = None,
    escalated: bool | None = None,
    reopen_count: int | None = None,
    sla_due_at: str | None = None,
) -> TicketRecord | None:
    backend = init_m1_db()
    existing = get_ticket(ticket_id)
    if existing is None:
        return None

    now = datetime.now(timezone.utc).isoformat()
    next_status = new_status or existing.status
    next_urg = new_urgency or existing.urgency
    next_dept = (
        assigned_department.strip()
        if assigned_department and assigned_department.strip()
        else existing.department
    )
    next_handler = (
        assigned_handler.strip()
        if assigned_handler and assigned_handler.strip()
        else existing.assigned_handler
    )
    next_tech = (
        assigned_technician.strip()
        if assigned_technician is not None and assigned_technician.strip()
        else existing.assigned_technician
    )
    next_escalated = existing.escalated if escalated is None else bool(escalated)
    next_reopen = existing.reopen_count if reopen_count is None else int(reopen_count)
    next_due = sla_due_at if sla_due_at is not None else existing.sla_due_at
    next_resolved_at = now if next_status == "resolved" else existing.resolved_at
    updated_summary = existing.summary
    if resolution_note and resolution_note.strip():
        updated_summary = f"{existing.summary} [Note: {resolution_note.strip()}]"

    if backend == "mongodb":
        get_mongo_db()["tickets"].update_one(
            {"ticket_id": ticket_id},
            {
                "$set": {
                    "status": next_status,
                    "urgency": next_urg,
                    "department": next_dept,
                    "assigned_handler": next_handler,
                    "assigned_technician": next_tech,
                    "summary": updated_summary,
                    "escalated": next_escalated,
                    "reopen_count": next_reopen,
                    "sla_due_at": next_due,
                    "resolved_at": next_resolved_at,
                    "updated_at": now,
                }
            },
        )
    else:
        with _sqlite_conn() as conn:
            conn.execute(
                """
                UPDATE tickets
                SET status = ?, urgency = ?, department = ?, assigned_handler = ?,
                    assigned_technician = ?, summary = ?, escalated = ?, reopen_count = ?,
                    sla_due_at = ?, resolved_at = ?, updated_at = ?
                WHERE ticket_id = ?
                """,
                (
                    next_status,
                    next_urg,
                    next_dept,
                    next_handler,
                    next_tech,
                    updated_summary,
                    1 if next_escalated else 0,
                    next_reopen,
                    next_due,
                    next_resolved_at,
                    now,
                    ticket_id,
                ),
            )

    append_ticket_event(
        ticket_id=ticket_id,
        actor_id=actor_id,
        actor_role=actor_role,
        event_type="status_updated",
        details={
            "previous_status": existing.status,
            "new_status": next_status,
            "urgency": next_urg,
            "assigned_technician": next_tech,
            "resolution_note": resolution_note,
        },
    )
    return get_ticket(ticket_id)


def transfer_ticket_scope(
    ticket_id: str,
    *,
    actor_id: str,
    actor_role: str,
    target_scope: str,
    reason: str,
) -> TicketRecord | None:
    backend = init_m1_db()
    existing = get_ticket(ticket_id)
    if existing is None:
        return None

    warden_id, _email, handler_name = SCOPE_HANDLER_MAP[target_scope]
    now = datetime.now(timezone.utc).isoformat()
    next_title = existing.title
    for scope_name in ("Hostel-A", "Hostel-B", "Hostel-C", "Central-Mess", "Campus-Common"):
        if scope_name != target_scope and scope_name in next_title:
            next_title = next_title.replace(scope_name, target_scope)

    if backend == "mongodb":
        get_mongo_db()["tickets"].update_one(
            {"ticket_id": ticket_id},
            {
                "$set": {
                    "hostel_block": target_scope,
                    "assigned_scope": target_scope,
                    "assigned_warden": warden_id,
                    "assigned_handler": handler_name,
                    "title": next_title,
                    "location_detail": target_scope,
                    "updated_at": now,
                }
            },
        )
    else:
        with _sqlite_conn() as conn:
            conn.execute(
                """
                UPDATE tickets
                SET hostel_block = ?, assigned_scope = ?, assigned_warden = ?,
                    assigned_handler = ?, title = ?, location_detail = ?, updated_at = ?
                WHERE ticket_id = ?
                """,
                (target_scope, target_scope, warden_id, handler_name, next_title, target_scope, now, ticket_id),
            )

    append_ticket_event(
        ticket_id=ticket_id,
        actor_id=actor_id,
        actor_role=actor_role,
        event_type="scope_transferred",
        details={
            "from_scope": existing.assigned_scope,
            "to_scope": target_scope,
            "reason": reason,
        },
    )
    return get_ticket(ticket_id)


def confirm_close_ticket(
    ticket_id: str,
    *,
    actor_id: str,
    rating: int,
    feedback: str | None = None,
) -> TicketRecord | None:
    backend = init_m1_db()
    now = datetime.now(timezone.utc).isoformat()
    fb_clean = feedback.strip() if feedback and feedback.strip() else None
    if backend == "mongodb":
        get_mongo_db()["tickets"].update_one(
            {"ticket_id": ticket_id},
            {"$set": {"status": "closed", "rating": rating, "feedback": fb_clean, "updated_at": now}},
        )
    else:
        with _sqlite_conn() as conn:
            conn.execute(
                "UPDATE tickets SET status = 'closed', rating = ?, feedback = ?, updated_at = ? WHERE ticket_id = ?",
                (rating, fb_clean, now, ticket_id),
            )
    append_ticket_event(
        ticket_id=ticket_id,
        actor_id=actor_id,
        actor_role="student",
        event_type="ticket_closed_with_rating",
        details={"rating": rating, "feedback": fb_clean},
    )
    return get_ticket(ticket_id)


def cancel_open_ticket(ticket_id: str, *, actor_id: str, reason: str | None = None) -> TicketRecord | None:
    backend = init_m1_db()
    now = datetime.now(timezone.utc).isoformat()
    if backend == "mongodb":
        get_mongo_db()["tickets"].update_one(
            {"ticket_id": ticket_id},
            {"$set": {"status": "cancelled", "updated_at": now}},
        )
    else:
        with _sqlite_conn() as conn:
            conn.execute(
                "UPDATE tickets SET status = 'cancelled', updated_at = ? WHERE ticket_id = ?",
                (now, ticket_id),
            )
    append_ticket_event(
        ticket_id=ticket_id,
        actor_id=actor_id,
        actor_role="student",
        event_type="ticket_cancelled",
        details={"reason": reason or "Withdrawn by student before staff assignment"},
    )
    return get_ticket(ticket_id)


def list_ticket_events(
    ticket_id: str | None = None,
    limit: int = 100,
    *,
    include_internal: bool = True,
) -> list[TicketEventRecord]:
    backend = init_m1_db()
    if backend == "mongodb":
        q = {"ticket_id": ticket_id} if ticket_id else {}
        docs = get_mongo_db()["ticket_events"].find(q).sort("timestamp", DESCENDING).limit(limit)
        evts = [_doc_to_event(d) for d in docs]
    else:
        with _sqlite_conn() as conn:
            if ticket_id:
                rows = conn.execute(
                    "SELECT * FROM ticket_events WHERE ticket_id = ? ORDER BY timestamp DESC LIMIT ?",
                    (ticket_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM ticket_events ORDER BY timestamp DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            evts = [_doc_to_event(r) for r in rows]
    if not include_internal:
        evts = [ev for ev in evts if not bool(ev.details.get("is_internal", False))]
    return evts


def get_notifications_for_user(user: AuthenticatedUser, limit: int = 15) -> list[TicketEventRecord]:
    """Return recent audit/notification events scoped strictly to the user's visible tickets."""
    visible_tickets = list_tickets_for_user(user)
    if user.role == "admin":
        return list_ticket_events(ticket_id=None, limit=limit)
    visible_ids = {t.ticket_id for t in visible_tickets}
    if not visible_ids:
        return []
    all_events = list_ticket_events(ticket_id=None, limit=200)
    return [ev for ev in all_events if ev.ticket_id in visible_ids][:limit]


def get_dashboard_summary_for_user(user: AuthenticatedUser) -> dict[str, Any]:
    """Compute real live KPIs, status breakdown, weekly trend, block health, and recent activity."""
    tickets = list_tickets_for_user(user)
    total = len(tickets)
    cancelled_cnt = sum(1 for t in tickets if t.status == "cancelled")
    open_cnt = sum(1 for t in tickets if t.status in ("open", "assigned", "escalated", "reopened"))
    in_prog_cnt = sum(1 for t in tickets if t.status == "in_progress")
    resolved_cnt = sum(1 for t in tickets if t.status in ("resolved", "closed"))
    overdue_cnt = sum(1 for t in tickets if t.is_overdue)
    denom = max(total - cancelled_cnt, 0)
    resolution_pct = round((resolved_cnt / denom) * 100) if denom > 0 else 0

    rated_scores = [t.rating for t in tickets if t.rating is not None]
    avg_rating = round(sum(rated_scores) / len(rated_scores), 2) if rated_scores else None
    satisfaction_pct = round((avg_rating / 5.0) * 100) if avg_rating is not None else None

    # Weekly trend across last 7 days
    now = datetime.now(timezone.utc).date()
    day_buckets: dict[str, int] = {}
    for offset in range(6, -1, -1):
        d = now - timedelta(days=offset)
        day_buckets[d.isoformat()] = 0
    for t in tickets:
        day_key = t.created_at[:10]
        if day_key in day_buckets:
            day_buckets[day_key] += 1
    weekly_trend = [
        {"day": datetime.fromisoformat(d).strftime("%a"), "date": d, "complaints": c}
        for d, c in day_buckets.items()
    ]

    status_breakdown = [
        {"name": "Pending", "value": open_cnt, "color": "#2563EB"},
        {"name": "In Progress", "value": in_prog_cnt, "color": "#16A34A"},
        {"name": "Resolved", "value": resolved_cnt, "color": "#7C3AED"},
    ]

    category_counts = dict(Counter(t.category for t in tickets))

    block_health = []
    for scope in ("Hostel-A", "Hostel-B", "Hostel-C", "Central-Mess", "Campus-Common"):
        scoped = [t for t in tickets if t.assigned_scope == scope]
        s_res = sum(1 for t in scoped if t.status in ("resolved", "closed"))
        s_overdue = sum(1 for t in scoped if t.is_overdue)
        s_sla_ok = round(((len(scoped) - s_overdue) / len(scoped)) * 100) if scoped else 100
        block_health.append(
            {
                "scope": scope,
                "total": len(scoped),
                "open": sum(1 for t in scoped if t.status not in ("resolved", "closed")),
                "resolved": s_res,
                "sla_compliance_pct": s_sla_ok,
            }
        )

    users = list_all_users()
    total_admins = sum(1 for u in users if u["role"] == "admin")
    total_students = sum(1 for u in users if u["role"] == "student")
    total_wardens = sum(1 for u in users if u["role"] == "warden")
    scope_students = sum(
        1
        for u in users
        if u["role"] == "student" and (u.get("hostel_block") == (user.assigned_scope or user.hostel_block))
    )

    recent_events = get_notifications_for_user(user, limit=8)

    return {
        "role": user.role,
        "assigned_scope": user.assigned_scope or user.hostel_block,
        "kpis": {
            "total_complaints": total,
            "open_requests": open_cnt,
            "in_progress": in_prog_cnt,
            "resolved": resolved_cnt,
            "cancelled": cancelled_cnt,
            "overdue": overdue_cnt,
            "resolution_rate_pct": resolution_pct,
            "satisfaction_rate_pct": satisfaction_pct,
            "avg_rating": avg_rating,
            "rated_count": len(rated_scores),
            "total_admins": total_admins,
            "total_students": total_students,
            "total_wardens": total_wardens,
            "total_operators": 0,
            "scope_students": scope_students,
        },
        "weekly_trend": weekly_trend,
        "status_breakdown": status_breakdown,
        "category_counts": category_counts,
        "block_health": block_health,
        "recent_activity": [ev.model_dump() for ev in recent_events],
    }


# ---------------------------------------------------------------------------
# Circulars & Block Bulletins
# ---------------------------------------------------------------------------
def list_circulars(scope_filter: str | None = None) -> list[CircularItem]:
    backend = init_m1_db()
    if backend == "mongodb":
        docs = get_mongo_db()["circulars"].find({}, {"_id": 0}).sort("id", ASCENDING)
        items = [CircularItem(**{**d, "target_scope": d.get("target_scope", "All")}) for d in docs]
    else:
        with _sqlite_conn() as conn:
            rows = conn.execute("SELECT * FROM circulars ORDER BY id ASC").fetchall()
            items = [
                CircularItem(
                    id=r["id"],
                    title=r["title"],
                    source=r["source"],
                    category=r["category"],
                    target_scope=r["target_scope"] or "All",
                    keywords=json.loads(r["keywords_json"] or "[]"),
                    content=r["content"],
                    updated_at=r["updated_at"],
                )
                for r in rows
            ]

    if scope_filter:
        return [c for c in items if c.target_scope in ("All", scope_filter)]
    return items


def upsert_circular(item: CircularItem) -> CircularItem:
    backend = init_m1_db()
    now = datetime.now(timezone.utc).isoformat()
    item_data = item.model_dump()
    item_data["updated_at"] = now
    if backend == "mongodb":
        get_mongo_db()["circulars"].update_one(
            {"id": item.id}, {"$set": item_data}, upsert=True
        )
        return CircularItem(**item_data)
    with _sqlite_conn() as conn:
        conn.execute(
            """
            INSERT INTO circulars (id, title, source, category, target_scope, keywords_json, content, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,
                source=excluded.source,
                category=excluded.category,
                target_scope=excluded.target_scope,
                keywords_json=excluded.keywords_json,
                content=excluded.content,
                updated_at=excluded.updated_at
            """,
            (
                item.id,
                item.title,
                item.source,
                item.category,
                item.target_scope,
                json.dumps(item.keywords),
                item.content,
                now,
            ),
        )
        return CircularItem(**item_data)


def delete_circular(circular_id: str) -> bool:
    backend = init_m1_db()
    if backend == "mongodb":
        res = get_mongo_db()["circulars"].delete_one({"id": circular_id})
        return res.deleted_count > 0
    with _sqlite_conn() as conn:
        cur = conn.execute("DELETE FROM circulars WHERE id = ?", (circular_id,))
        return cur.rowcount > 0
