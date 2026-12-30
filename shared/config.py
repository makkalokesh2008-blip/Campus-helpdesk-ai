"""Shared environment loader and configuration helpers across module_jwt and Modules 1-4."""

from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
KNOWLEDGE_BASE_DIR = ROOT_DIR / "module_3" / "knowledge_base"
CIRCULARS_JSON_PATH = KNOWLEDGE_BASE_DIR / "campus_circulars.json"

_ENV_LOADED = False


def load_root_env() -> None:
    """Load variables from repository `.env` once if not already present in os.environ."""
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    _ENV_LOADED = True
    env_path = ROOT_DIR / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def get_cors_origins() -> list[str]:
    """Parse CORS_ORIGINS env var into a clean explicit origin list (no wildcard with credentials)."""
    load_root_env()
    raw = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost,http://127.0.0.1",
    )
    origins = [origin.strip() for origin in raw.split(",") if origin.strip() and origin.strip() != "*"]
    return origins or ["http://localhost:5173"]
