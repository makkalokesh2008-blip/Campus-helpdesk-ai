"""MongoDB Atlas primary persistence + explicit test-only SQLite fallback for module_jwt."""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Literal

import certifi
from pymongo import ASCENDING, MongoClient

from shared.auth import UserRole, hash_password, load_root_env
from shared.config import ROOT_DIR

load_root_env()

logger = logging.getLogger("campus_helpdesk.jwt.db")

ALLOWLIST_FIXTURE_PATH = ROOT_DIR / "module_1" / "data" / "student_allowlist.json"

StorageBackend = Literal["mongodb", "sqlite_fallback"]

_mongo_client: MongoClient | None = None
_cached_backend: StorageBackend | None = None
_cached_uri: str | None = None
_seeded_once: bool = False

# Legacy prototype seed emails replaced by the canonical KL University @kluniversity.in roster
_LEGACY_SEED_EMAILS = (
    "warden@campus.edu",
    "operator@campus.edu",
    "student@campus.edu",
    "student2@campus.edu",
    "neo@campus.edu",
    "admin@campus.edu",
    "warden.a@campus.edu",
    "warden.b@campus.edu",
    "warden.c@campus.edu",
    "warden.mess@campus.edu",
    "lokesh@campus.edu",
    "student.a@campus.edu",
    "student.c@campus.edu",
)


def reset_storage_cache() -> None:
    """Reset cached storage selection and seed flag (useful in tests when env vars change)."""
    global _mongo_client, _cached_backend, _cached_uri, _seeded_once
    if _mongo_client is not None:
        try:
            _mongo_client.close()
        except Exception:
            pass
    _mongo_client = None
    _cached_backend = None
    _cached_uri = None
    _seeded_once = False


def _get_fallback_db_path() -> Path:
    raw = os.getenv("AUTH_FALLBACK_DB_PATH", "module_jwt/data/auth_fallback.db")
    path = Path(raw)
    if not path.is_absolute():
        path = ROOT_DIR / path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def get_storage_backend() -> StorageBackend:
    """Select MongoDB Atlas/local when reachable; fall back to SQLite only if permitted."""
    global _mongo_client, _cached_backend, _cached_uri
    load_root_env()

    mode = os.getenv("STORAGE_BACKEND", "auto").strip().lower()
    uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017").strip()
    allow_fallback = os.getenv("ALLOW_SQLITE_FALLBACK", "true").lower() in ("1", "true", "yes")

    if mode in ("sqlite", "sqlite_fallback"):
        _cached_backend = "sqlite_fallback"
        return "sqlite_fallback"

    if _cached_backend is not None and _cached_uri == uri:
        return _cached_backend

    if not uri:
        if mode == "mongo" or not allow_fallback:
            raise RuntimeError("MONGODB_URI is empty while MongoDB storage is required")
        _cached_backend = "sqlite_fallback"
        _cached_uri = uri
        return "sqlite_fallback"

    try:
        kwargs: dict[str, Any] = {
            "serverSelectionTimeoutMS": 5000,
            "connectTimeoutMS": 5000,
        }
        if uri.startswith("mongodb+srv://") or "tls=true" in uri.lower() or "ssl=true" in uri.lower():
            kwargs["tlsCAFile"] = certifi.where()
        client = MongoClient(uri, **kwargs)
        client.admin.command("ping")
        _mongo_client = client
        _cached_uri = uri
        _cached_backend = "mongodb"
        return "mongodb"
    except Exception as exc:
        if mode == "mongo" or not allow_fallback:
            raise RuntimeError(f"MongoDB connection required but unavailable: {exc}") from exc
        logger.warning("MongoDB unreachable (%s); using explicit test-only SQLite fallback", exc)
        _cached_uri = uri
        _cached_backend = "sqlite_fallback"
        return "sqlite_fallback"


def get_mongo_db():
    backend = get_storage_backend()
    if backend != "mongodb" or _mongo_client is None:
        raise RuntimeError("MongoDB is not active")
    db_name = os.getenv("MONGODB_DB_NAME", "campus_helpdesk")
    return _mongo_client[db_name]


@contextmanager
def _sqlite_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(_get_fallback_db_path()), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def is_allowlist_enforced() -> bool:
    return os.getenv("STUDENT_ALLOWLIST_ENFORCED", "false").lower() in ("1", "true", "yes")


def _load_allowlist_fixture() -> list[dict[str, Any]]:
    if not ALLOWLIST_FIXTURE_PATH.is_file():
        return []
    return json.loads(ALLOWLIST_FIXTURE_PATH.read_text(encoding="utf-8"))


def _split_name(full_name: str) -> tuple[str, str]:
    parts = [p for p in (full_name or "").strip().split() if p]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return parts[0], ""
    return parts[0], " ".join(parts[1:])


def _seed_records() -> list[dict[str, Any]]:
    raw_admin_email = os.getenv("ADMIN_SEED_EMAIL", "admin@kluniversity.in").strip().lower()
    admin_email = raw_admin_email if raw_admin_email.endswith("@kluniversity.in") else "admin@kluniversity.in"
    admin_pw = os.getenv("ADMIN_SEED_PASSWORD", "CampusAdmin!2026")
    warden_pw = os.getenv("WARDEN_SEED_PASSWORD", "CampusWarden!2026")

    records: list[dict[str, Any]] = [
        {
            "user_id": "adm-ops-01",
            "email": admin_email,
            "first_name": "Campus",
            "last_name": "Admin",
            "full_name": "KL Campus Admin",
            "role": "admin",
            "hostel_block": "All",
            "assigned_scope": "Campus-Common",
            "roll_number": None,
            "room_number": None,
            "password": admin_pw,
        },
        {
            "user_id": "war-anitha-a",
            "email": "warden.a@kluniversity.in",
            "first_name": "Anitha",
            "last_name": "Rao",
            "full_name": "Dr. Anitha Rao",
            "role": "warden",
            "hostel_block": "Hostel-A",
            "assigned_scope": "Hostel-A",
            "roll_number": None,
            "room_number": None,
            "password": warden_pw,
        },
        {
            "user_id": "war-sharma-b",
            "email": "warden.b@kluniversity.in",
            "first_name": "R. K.",
            "last_name": "Sharma",
            "full_name": "Dr. R. K. Sharma",
            "role": "warden",
            "hostel_block": "Hostel-B",
            "assigned_scope": "Hostel-B",
            "roll_number": None,
            "room_number": None,
            "password": warden_pw,
        },
        {
            "user_id": "war-karthik-c",
            "email": "warden.c@kluniversity.in",
            "first_name": "Karthik",
            "last_name": "Nair",
            "full_name": "Dr. Karthik Nair",
            "role": "warden",
            "hostel_block": "Hostel-C",
            "assigned_scope": "Hostel-C",
            "roll_number": None,
            "room_number": None,
            "password": warden_pw,
        },
        {
            "user_id": "war-meera-mess",
            "email": "warden.mess@kluniversity.in",
            "first_name": "Meera",
            "last_name": "Iyer",
            "full_name": "Prof. Meera Iyer",
            "role": "warden",
            "hostel_block": "Central-Mess",
            "assigned_scope": "Central-Mess",
            "roll_number": None,
            "room_number": None,
            "password": warden_pw,
        },
    ]
    return records


def ensure_seed_users(*, force_password_reset: bool | None = None) -> tuple[StorageBackend, int]:
    """Idempotently seed strict 3-role roster: 1 Admin, 4 Wardens (A/B/C/Mess), and demo Students."""
    backend = get_storage_backend()
    now = datetime.now(timezone.utc).isoformat()
    seeds = _seed_records()
    allowlist_seeds = _load_allowlist_fixture()

    if force_password_reset is None:
        reset_pw = os.getenv("RESET_SEED_PASSWORDS", "false").lower() in ("1", "true", "yes")
    else:
        reset_pw = force_password_reset

    if backend == "mongodb":
        db = get_mongo_db()
        users = db["users"]
        tokens = db["refresh_tokens"]
        allowlist = db["student_allowlist"]

        users.create_index([("email", ASCENDING)], unique=True)
        users.create_index([("user_id", ASCENDING)], unique=True)
        # Drop any legacy sparse index on roll_number before creating partial unique string index
        try:
            users.drop_index("roll_number_1")
        except Exception:
            pass
        users.update_many({"roll_number": None}, {"$unset": {"roll_number": ""}})
        users.create_index(
            [("roll_number", ASCENDING)],
            unique=True,
            partialFilterExpression={"roll_number": {"$type": "string"}},
        )
        tokens.create_index([("jti", ASCENDING)], unique=True)
        tokens.create_index([("user_id", ASCENDING)])
        allowlist.create_index([("email", ASCENDING)], unique=True)

        # Retire any legacy operator/warden/@campus.edu accounts strictly
        users.delete_many({"$or": [{"email": {"$in": list(_LEGACY_SEED_EMAILS)}}, {"role": "operator"}]})

        for rec in seeds:
            existing = users.find_one({"$or": [{"email": rec["email"]}, {"user_id": rec["user_id"]}]})
            if existing is None:
                doc = {
                    "user_id": rec["user_id"],
                    "email": rec["email"],
                    "first_name": rec.get("first_name", ""),
                    "last_name": rec.get("last_name", ""),
                    "full_name": rec["full_name"],
                    "role": rec["role"],
                    "hostel_block": rec["hostel_block"],
                    "assigned_scope": rec["assigned_scope"],
                    "room_number": rec["room_number"],
                    "password_hash": hash_password(rec["password"]),
                    "is_active": True,
                    "created_at": now,
                }
                if rec.get("roll_number"):
                    doc["roll_number"] = rec["roll_number"]
                users.insert_one(doc)
            elif reset_pw or not existing.get("assigned_scope") or existing.get("email") != rec["email"]:
                update_doc: dict[str, Any] = {
                    "email": rec["email"],
                    "first_name": rec.get("first_name", ""),
                    "last_name": rec.get("last_name", ""),
                    "full_name": rec["full_name"],
                    "role": rec["role"],
                    "hostel_block": rec["hostel_block"],
                    "assigned_scope": rec["assigned_scope"],
                    "room_number": rec["room_number"],
                    "is_active": True,
                }
                if rec.get("roll_number"):
                    update_doc["roll_number"] = rec["roll_number"]
                if reset_pw:
                    update_doc["password_hash"] = hash_password(rec["password"])
                users.update_one({"user_id": existing["user_id"]}, {"$set": update_doc})

        if allowlist.count_documents({}) == 0:
            for entry in allowlist_seeds:
                allowlist.update_one(
                    {"email": entry["email"].lower()},
                    {
                        "$setOnInsert": {
                            "email": entry["email"].lower(),
                            "full_name": entry.get("full_name", ""),
                            "hostel_block": entry.get("hostel_block", "Hostel-B"),
                            "roll_number": entry.get("roll_number"),
                            "active": bool(entry.get("active", True)),
                            "added_at": now,
                        }
                    },
                    upsert=True,
                )
        return backend, int(users.count_documents({}))

    with _sqlite_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('student', 'warden', 'admin')),
                hostel_block TEXT,
                assigned_scope TEXT,
                roll_number TEXT,
                room_number TEXT,
                password_hash TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
            """
        )
        # Ensure new columns exist & retire 'operator' from role CHECK constraint if opening older DB
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
        for col_name in ("first_name", "last_name", "assigned_scope", "roll_number", "room_number"):
            if col_name not in cols:
                conn.execute(f"ALTER TABLE users ADD COLUMN {col_name} TEXT")

        ddl_row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='users'"
        ).fetchone()
        if ddl_row and ddl_row["sql"] and "'operator'" in ddl_row["sql"]:
            conn.execute("DELETE FROM users WHERE role = 'operator'")
            conn.execute("ALTER TABLE users RENAME TO users_old")
            conn.execute(
                """
                CREATE TABLE users (
                    user_id TEXT PRIMARY KEY,
                    email TEXT NOT NULL UNIQUE,
                    full_name TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('student', 'warden', 'admin')),
                    hostel_block TEXT,
                    assigned_scope TEXT,
                    roll_number TEXT,
                    room_number TEXT,
                    password_hash TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                INSERT INTO users (
                    user_id, email, full_name, role, hostel_block, assigned_scope,
                    roll_number, room_number, password_hash, is_active, created_at
                )
                SELECT user_id, email, full_name, role, hostel_block, assigned_scope,
                       roll_number, room_number, password_hash, is_active, created_at
                FROM users_old
                """
            )
            conn.execute("DROP TABLE users_old")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS refresh_tokens (
                jti TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                revoked INTEGER NOT NULL DEFAULT 0,
                replaced_by TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS student_allowlist (
                email TEXT PRIMARY KEY,
                full_name TEXT NOT NULL DEFAULT '',
                hostel_block TEXT,
                roll_number TEXT,
                active INTEGER NOT NULL DEFAULT 1,
                added_at TEXT NOT NULL
            )
            """
        )

        placeholders = ",".join("?" for _ in _LEGACY_SEED_EMAILS)
        conn.execute(f"DELETE FROM users WHERE email IN ({placeholders})", _LEGACY_SEED_EMAILS)

        for rec in seeds:
            existing = conn.execute(
                "SELECT user_id, assigned_scope FROM users WHERE email = ?", (rec["email"],)
            ).fetchone()
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO users (
                        user_id, email, full_name, role, hostel_block, assigned_scope,
                        roll_number, room_number, password_hash, is_active, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                    """,
                    (
                        rec["user_id"],
                        rec["email"],
                        rec["full_name"],
                        rec["role"],
                        rec["hostel_block"],
                        rec["assigned_scope"],
                        rec["roll_number"],
                        rec["room_number"],
                        hash_password(rec["password"]),
                        now,
                    ),
                )
            elif reset_pw or not existing["assigned_scope"]:
                conn.execute(
                    """
                    UPDATE users
                    SET full_name = ?, role = ?, hostel_block = ?, assigned_scope = ?,
                        roll_number = ?, room_number = ?, is_active = 1
                    WHERE email = ?
                    """,
                    (
                        rec["full_name"],
                        rec["role"],
                        rec["hostel_block"],
                        rec["assigned_scope"],
                        rec["roll_number"],
                        rec["room_number"],
                        rec["email"],
                    ),
                )
                if reset_pw:
                    conn.execute(
                        "UPDATE users SET password_hash = ? WHERE email = ?",
                        (hash_password(rec["password"]), rec["email"]),
                    )

        cnt_allow = conn.execute("SELECT COUNT(*) AS cnt FROM student_allowlist").fetchone()
        if cnt_allow and int(cnt_allow["cnt"]) == 0:
            for entry in allowlist_seeds:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO student_allowlist (email, full_name, hostel_block, roll_number, active, added_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entry["email"].lower(),
                        entry.get("full_name", ""),
                        entry.get("hostel_block", "Hostel-B"),
                        entry.get("roll_number"),
                        1 if entry.get("active", True) else 0,
                        now,
                    ),
                )

        row = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()
        return backend, int(row["cnt"]) if row else 0


def init_auth_db() -> tuple[StorageBackend, int]:
    """Initialize auth store and run ensure_seed_users once per process lifecycle."""
    global _seeded_once
    if not _seeded_once:
        _seeded_once = True
        return ensure_seed_users()
    backend = get_storage_backend()
    if backend == "mongodb":
        return backend, int(get_mongo_db()["users"].count_documents({}))
    with _sqlite_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()
        return backend, int(row["cnt"]) if row else 0


def _normalize_user(doc: dict[str, Any] | sqlite3.Row | None) -> dict[str, Any] | None:
    if doc is None:
        return None
    d = dict(doc)
    d.pop("_id", None)
    d["is_active"] = bool(d.get("is_active", True))
    if not d.get("assigned_scope"):
        d["assigned_scope"] = d.get("hostel_block")
    if not d.get("first_name"):
        fn, ln = _split_name(str(d.get("full_name", "")))
        d["first_name"] = fn
        d.setdefault("last_name", ln)
    d.setdefault("last_name", "")
    return d


def get_user_by_email(email: str) -> dict[str, Any] | None:
    backend, _ = init_auth_db()
    clean = email.strip().lower()
    if backend == "mongodb":
        return _normalize_user(get_mongo_db()["users"].find_one({"email": clean}))
    with _sqlite_conn() as conn:
        return _normalize_user(conn.execute("SELECT * FROM users WHERE email = ?", (clean,)).fetchone())


def get_user_by_roll_number(roll_number: str) -> dict[str, Any] | None:
    backend, _ = init_auth_db()
    clean = roll_number.strip().upper()
    if not clean:
        return None
    if backend == "mongodb":
        return _normalize_user(get_mongo_db()["users"].find_one({"roll_number": clean}))
    with _sqlite_conn() as conn:
        return _normalize_user(conn.execute("SELECT * FROM users WHERE UPPER(roll_number) = ?", (clean,)).fetchone())


def get_user_by_id(user_id: str) -> dict[str, Any] | None:
    backend, _ = init_auth_db()
    if backend == "mongodb":
        return _normalize_user(get_mongo_db()["users"].find_one({"user_id": user_id}))
    with _sqlite_conn() as conn:
        return _normalize_user(conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone())


def list_all_users() -> list[dict[str, Any]]:
    backend, _ = init_auth_db()
    if backend == "mongodb":
        docs = get_mongo_db()["users"].find({}, {"_id": 0, "password_hash": 0}).sort("created_at", -1)
        return [_normalize_user(d) for d in docs if d is not None]  # type: ignore[misc]
    with _sqlite_conn() as conn:
        rows = conn.execute(
            """
            SELECT user_id, email, first_name, last_name, full_name, role, hostel_block, assigned_scope,
                   roll_number, room_number, is_active, created_at
            FROM users ORDER BY created_at DESC
            """
        ).fetchall()
        return [_normalize_user(r) for r in rows if r is not None]  # type: ignore[misc]


def create_user(
    *,
    email: str,
    full_name: str,
    role: UserRole,
    hostel_block: str | None,
    password: str,
    first_name: str | None = None,
    last_name: str | None = None,
    assigned_scope: str | None = None,
    roll_number: str | None = None,
    room_number: str | None = None,
) -> dict[str, Any]:
    backend, _ = init_auth_db()
    now = datetime.now(timezone.utc).isoformat()
    prefix = {"student": "stu", "warden": "war", "admin": "adm"}[role]
    user_id = f"{prefix}-{uuid.uuid4().hex[:8]}"
    scope = assigned_scope or hostel_block
    fn, ln = (first_name, last_name) if first_name is not None else _split_name(full_name)
    combined_name = f"{(fn or '').strip()} {(ln or '').strip()}".strip() or full_name.strip()
    norm_roll = roll_number.strip().upper() if roll_number and roll_number.strip() else None
    doc = {
        "user_id": user_id,
        "email": email.strip().lower(),
        "first_name": (fn or "").strip(),
        "last_name": (ln or "").strip(),
        "full_name": combined_name,
        "role": role,
        "hostel_block": hostel_block,
        "assigned_scope": scope,
        "roll_number": norm_roll,
        "room_number": room_number.strip() if room_number and room_number.strip() else None,
        "password_hash": hash_password(password),
        "is_active": True,
        "created_at": now,
    }

    if backend == "mongodb":
        insert_doc = dict(doc)
        if not insert_doc.get("roll_number"):
            insert_doc.pop("roll_number", None)
        get_mongo_db()["users"].insert_one(insert_doc)
        return _normalize_user(doc)  # type: ignore[return-value]

    with _sqlite_conn() as conn:
        conn.execute(
            """
            INSERT INTO users (
                user_id, email, first_name, last_name, full_name, role, hostel_block, assigned_scope,
                roll_number, room_number, password_hash, is_active, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                doc["user_id"],
                doc["email"],
                doc["first_name"],
                doc["last_name"],
                doc["full_name"],
                doc["role"],
                doc["hostel_block"],
                doc["assigned_scope"],
                doc["roll_number"],
                doc["room_number"],
                doc["password_hash"],
                doc["created_at"],
            ),
        )
        return _normalize_user(doc)  # type: ignore[return-value]


def update_user_password(user_id: str, new_password: str) -> bool:
    backend, _ = init_auth_db()
    new_hash = hash_password(new_password)
    if backend == "mongodb":
        res = get_mongo_db()["users"].update_one(
            {"user_id": user_id}, {"$set": {"password_hash": new_hash}}
        )
        revoke_all_user_refresh_tokens(user_id)
        return res.matched_count > 0

    with _sqlite_conn() as conn:
        cur = conn.execute(
            "UPDATE users SET password_hash = ? WHERE user_id = ?", (new_hash, user_id)
        )
        conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE user_id = ?", (user_id,))
        return cur.rowcount > 0


def update_user_profile(
    user_id: str,
    *,
    full_name: str | None = None,
    room_number: str | None = None,
) -> dict[str, Any] | None:
    backend, _ = init_auth_db()
    updates: dict[str, Any] = {}
    if full_name is not None:
        updates["full_name"] = full_name.strip()
    if room_number is not None:
        updates["room_number"] = room_number.strip()
    if not updates:
        return get_user_by_id(user_id)

    if backend == "mongodb":
        res = get_mongo_db()["users"].find_one_and_update(
            {"user_id": user_id},
            {"$set": updates},
            return_document=True,
        )
        return _normalize_user(res)

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    vals = list(updates.values()) + [user_id]
    with _sqlite_conn() as conn:
        conn.execute(f"UPDATE users SET {set_clause} WHERE user_id = ?", vals)
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        return _normalize_user(row)


def update_user_hostel_block(user_id: str, hostel_block: str) -> dict[str, Any] | None:
    backend, _ = init_auth_db()
    if backend == "mongodb":
        res = get_mongo_db()["users"].find_one_and_update(
            {"user_id": user_id},
            {"$set": {"hostel_block": hostel_block, "assigned_scope": hostel_block}},
            return_document=True,
        )
        return _normalize_user(res)

    with _sqlite_conn() as conn:
        conn.execute(
            "UPDATE users SET hostel_block = ?, assigned_scope = ? WHERE user_id = ?",
            (hostel_block, hostel_block, user_id),
        )
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        return _normalize_user(row)


def set_user_active(user_id: str, is_active: bool) -> dict[str, Any] | None:
    backend, _ = init_auth_db()
    if backend == "mongodb":
        res = get_mongo_db()["users"].find_one_and_update(
            {"user_id": user_id},
            {"$set": {"is_active": bool(is_active)}},
            return_document=True,
        )
        if not is_active:
            revoke_all_user_refresh_tokens(user_id)
        return _normalize_user(res)

    with _sqlite_conn() as conn:
        conn.execute("UPDATE users SET is_active = ? WHERE user_id = ?", (1 if is_active else 0, user_id))
        if not is_active:
            conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE user_id = ?", (user_id,))
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        return _normalize_user(row)


# ---------------------------------------------------------------------------
# Refresh Token Rotation & Revocation
# ---------------------------------------------------------------------------
def store_refresh_token(jti: str, user_id: str, expires_at: int) -> None:
    backend, _ = init_auth_db()
    now = datetime.now(timezone.utc).isoformat()
    if backend == "mongodb":
        get_mongo_db()["refresh_tokens"].insert_one(
            {
                "jti": jti,
                "user_id": user_id,
                "expires_at": expires_at,
                "revoked": False,
                "replaced_by": None,
                "created_at": now,
            }
        )
        return

    with _sqlite_conn() as conn:
        conn.execute(
            """
            INSERT INTO refresh_tokens (jti, user_id, expires_at, revoked, replaced_by, created_at)
            VALUES (?, ?, ?, 0, NULL, ?)
            """,
            (jti, user_id, expires_at, now),
        )


def rotate_refresh_token(old_jti: str, new_jti: str, user_id: str, new_expires_at: int) -> bool:
    backend, _ = init_auth_db()
    now = datetime.now(timezone.utc).isoformat()

    if backend == "mongodb":
        col = get_mongo_db()["refresh_tokens"]
        existing = col.find_one({"jti": old_jti, "user_id": user_id})
        if existing is None:
            return False
        if existing.get("revoked"):
            col.update_many({"user_id": user_id}, {"$set": {"revoked": True}})
            return False
        col.update_one({"jti": old_jti}, {"$set": {"revoked": True, "replaced_by": new_jti}})
        col.insert_one(
            {
                "jti": new_jti,
                "user_id": user_id,
                "expires_at": new_expires_at,
                "revoked": False,
                "replaced_by": None,
                "created_at": now,
            }
        )
        return True

    with _sqlite_conn() as conn:
        existing = conn.execute(
            "SELECT * FROM refresh_tokens WHERE jti = ? AND user_id = ?", (old_jti, user_id)
        ).fetchone()
        if existing is None:
            return False
        if int(existing["revoked"]) == 1:
            conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE user_id = ?", (user_id,))
            return False
        conn.execute(
            "UPDATE refresh_tokens SET revoked = 1, replaced_by = ? WHERE jti = ?",
            (new_jti, old_jti),
        )
        conn.execute(
            """
            INSERT INTO refresh_tokens (jti, user_id, expires_at, revoked, replaced_by, created_at)
            VALUES (?, ?, ?, 0, NULL, ?)
            """,
            (new_jti, user_id, new_expires_at, now),
        )
        return True


def revoke_refresh_token(jti: str) -> None:
    backend, _ = init_auth_db()
    if backend == "mongodb":
        get_mongo_db()["refresh_tokens"].update_one({"jti": jti}, {"$set": {"revoked": True}})
        return
    with _sqlite_conn() as conn:
        conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE jti = ?", (jti,))


def revoke_all_user_refresh_tokens(user_id: str) -> None:
    backend, _ = init_auth_db()
    if backend == "mongodb":
        get_mongo_db()["refresh_tokens"].update_many({"user_id": user_id}, {"$set": {"revoked": True}})
        return
    with _sqlite_conn() as conn:
        conn.execute("UPDATE refresh_tokens SET revoked = 1 WHERE user_id = ?", (user_id,))


# ---------------------------------------------------------------------------
# Student Allowlist Management
# ---------------------------------------------------------------------------
def is_email_allowlisted(email: str) -> bool:
    backend, _ = init_auth_db()
    clean = email.strip().lower()
    if backend == "mongodb":
        doc = get_mongo_db()["student_allowlist"].find_one({"email": clean, "active": True})
        return doc is not None
    with _sqlite_conn() as conn:
        row = conn.execute(
            "SELECT email FROM student_allowlist WHERE email = ? AND active = 1", (clean,)
        ).fetchone()
        return row is not None


def list_allowlist() -> list[dict[str, Any]]:
    backend, _ = init_auth_db()
    if backend == "mongodb":
        docs = get_mongo_db()["student_allowlist"].find({}, {"_id": 0}).sort("email", 1)
        return [dict(d) for d in docs]
    with _sqlite_conn() as conn:
        rows = conn.execute("SELECT * FROM student_allowlist ORDER BY email ASC").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["active"] = bool(d.get("active", 1))
            out.append(d)
        return out


def upsert_allowlist_entry(
    *,
    email: str,
    full_name: str,
    hostel_block: str | None,
    roll_number: str | None,
    active: bool = True,
) -> dict[str, Any]:
    backend, _ = init_auth_db()
    clean = email.strip().lower()
    now = datetime.now(timezone.utc).isoformat()
    doc = {
        "email": clean,
        "full_name": full_name.strip(),
        "hostel_block": hostel_block,
        "roll_number": roll_number,
        "active": bool(active),
        "added_at": now,
    }
    if backend == "mongodb":
        get_mongo_db()["student_allowlist"].update_one(
            {"email": clean}, {"$set": doc}, upsert=True
        )
        return doc
    with _sqlite_conn() as conn:
        conn.execute(
            """
            INSERT INTO student_allowlist (email, full_name, hostel_block, roll_number, active, added_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(email) DO UPDATE SET
                full_name=excluded.full_name,
                hostel_block=excluded.hostel_block,
                roll_number=excluded.roll_number,
                active=excluded.active
            """,
            (clean, doc["full_name"], hostel_block, roll_number, 1 if active else 0, now),
        )
        return doc


def remove_allowlist_entry(email: str) -> bool:
    backend, _ = init_auth_db()
    clean = email.strip().lower()
    if backend == "mongodb":
        res = get_mongo_db()["student_allowlist"].delete_one({"email": clean})
        return res.deleted_count > 0
    with _sqlite_conn() as conn:
        cur = conn.execute("DELETE FROM student_allowlist WHERE email = ?", (clean,))
        return cur.rowcount > 0
