r"""Standalone Viva Script — Live MongoDB Atlas Ping & All 5 Service /health Probes.

Run directly (NEVER prints secrets or MONGODB_URI):
  .\.venv\Scripts\python.exe scripts\viva\test_atlas_and_health.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import certifi
import httpx
from pymongo import MongoClient

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from module_jwt.security import load_root_env

load_root_env()

PORTS = [
    ("module_jwt", 8000),
    ("module_1", 8001),
    ("module_2", 8002),
    ("module_3", 8003),
    ("module_4", 8004),
]


def main() -> None:
    uri = os.getenv("MONGODB_URI", "").strip()
    db_name = os.getenv("MONGODB_DB_NAME", "campus_helpdesk")
    print("\n=== MongoDB Atlas / Storage Audit ===")
    if uri:
        try:
            client = MongoClient(uri, serverSelectionTimeoutMS=5000, tlsCAFile=certifi.where())
            ping = client.admin.command("ping")
            db = client[db_name]
            cols = ["users", "refresh_tokens", "student_allowlist", "tickets", "ticket_events", "circulars"]
            counts = {c: db[c].count_documents({}) for c in cols}
            print(f"Ping     : {ping}")
            print(f"Database : {db_name}")
            print(f"Counts   : {counts}")
        except Exception as exc:
            print(f"Atlas    : UNREACHABLE ({type(exc).__name__} — add current public IP in MongoDB Atlas Network Access)")
            from module_jwt.db import list_all_users
            from module_1.backend.db import list_circulars
            print(f"Fallback : SQLite active | users={len(list_all_users())}, circulars={len(list_circulars())}")
    else:
        print("MONGODB_URI not set in local .env.")

    print("\n=== Microservice /health Checks (:8000 - :8004) ===")
    with httpx.Client(timeout=3.0) as http:
        for name, port in PORTS:
            url = f"http://127.0.0.1:{port}/health"
            try:
                r = http.get(url)
                print(f"[{r.status_code}] {name:12s} ({url}) -> {r.json()}")
            except Exception as exc:
                print(f"[OFFLINE] {name:12s} ({url}) -> {type(exc).__name__}")


if __name__ == "__main__":
    main()
