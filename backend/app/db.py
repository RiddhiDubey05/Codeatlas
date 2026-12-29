import json
import sqlite3
from pathlib import Path


class Cache:
    def __init__(self, path: str):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS explanations (commit_id TEXT NOT NULL, mode TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(commit_id, mode))")

    def get(self, commit_id: str, mode: str) -> dict | None:
        with sqlite3.connect(self.path) as conn:
            row = conn.execute("SELECT payload FROM explanations WHERE commit_id = ? AND mode = ?", (commit_id, mode)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, commit_id: str, mode: str, payload: dict) -> None:
        with sqlite3.connect(self.path) as conn:
            conn.execute("INSERT OR REPLACE INTO explanations VALUES (?, ?, ?)", (commit_id, mode, json.dumps(payload)))

