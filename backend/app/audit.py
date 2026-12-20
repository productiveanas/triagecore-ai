"""Persistent SQLite HITL approval queue + tamper-evident SHA-256 hash-chained audit log."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

GENESIS_HASH = "0" * 64


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _compute_entry_hash(prev_hash: str, event_type: str, payload_json: str, created_at: str) -> str:
    raw = f"{prev_hash}|{event_type}|{payload_json}|{created_at}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class AuditStore:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS approval_items (
                    id TEXT PRIMARY KEY,
                    query TEXT NOT NULL,
                    topic TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    controlling_doc TEXT NOT NULL,
                    superseded_doc TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    reviewer TEXT,
                    note TEXT,
                    created_at TEXT NOT NULL,
                    decided_at TEXT
                );
                CREATE TABLE IF NOT EXISTS audit_chain (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    prev_hash TEXT NOT NULL,
                    entry_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            conn.commit()

    def append_event(self, event_type: str, payload: dict) -> dict:
        payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        created_at = _now_iso()
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT entry_hash FROM audit_chain ORDER BY seq DESC LIMIT 1").fetchone()
            prev_hash = row["entry_hash"] if row else GENESIS_HASH
            entry_hash = _compute_entry_hash(prev_hash, event_type, payload_json, created_at)
            cur = conn.execute(
                """
                INSERT INTO audit_chain (event_type, payload_json, prev_hash, entry_hash, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (event_type, payload_json, prev_hash, entry_hash, created_at),
            )
            conn.commit()
            return {
                "seq": cur.lastrowid,
                "event_type": event_type,
                "payload": payload,
                "prev_hash": prev_hash,
                "entry_hash": entry_hash,
                "created_at": created_at,
            }

    def verify_chain(self) -> dict:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM audit_chain ORDER BY seq ASC").fetchall()
        expected_prev = GENESIS_HASH
        for r in rows:
            if r["prev_hash"] != expected_prev:
                return {"valid": False, "checked": r["seq"], "broken_at": r["seq"], "reason": "prev_hash mismatch"}
            recomputed = _compute_entry_hash(r["prev_hash"], r["event_type"], r["payload_json"], r["created_at"])
            if recomputed != r["entry_hash"]:
                return {"valid": False, "checked": r["seq"], "broken_at": r["seq"], "reason": "entry_hash tampered"}
            expected_prev = r["entry_hash"]
        return {"valid": True, "checked": len(rows), "broken_at": None, "head_hash": expected_prev}

    def list_chain(self, limit: int = 50) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_chain ORDER BY seq DESC LIMIT ?",
                (max(1, min(limit, 200)),),
            ).fetchall()
        return [
            {
                "seq": r["seq"],
                "event_type": r["event_type"],
                "payload": json.loads(r["payload_json"]),
                "prev_hash": r["prev_hash"],
                "entry_hash": r["entry_hash"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    def create_approval_if_needed(
        self,
        *,
        query: str,
        topic: str,
        summary: str,
        severity: str,
        controlling_doc: str,
        superseded_doc: str,
    ) -> dict:
        with self._lock, self._connect() as conn:
            existing = conn.execute(
                "SELECT * FROM approval_items WHERE topic = ? AND status = 'pending' LIMIT 1",
                (topic,),
            ).fetchone()
            if existing:
                return dict(existing)
            item_id = f"apr_{uuid.uuid4().hex[:10]}"
            created_at = _now_iso()
            conn.execute(
                """
                INSERT INTO approval_items
                    (id, query, topic, summary, severity, controlling_doc, superseded_doc, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)
                """,
                (item_id, query, topic, summary, severity, controlling_doc, superseded_doc, created_at),
            )
            conn.commit()
        item = {
            "id": item_id,
            "query": query,
            "topic": topic,
            "summary": summary,
            "severity": severity,
            "controlling_doc": controlling_doc,
            "superseded_doc": superseded_doc,
            "status": "pending",
            "reviewer": None,
            "note": None,
            "created_at": created_at,
            "decided_at": None,
        }
        self.append_event("approval_created", {"id": item_id, "topic": topic, "severity": severity})
        return item

    def list_approvals(self) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM approval_items ORDER BY created_at DESC LIMIT 100").fetchall()
        return [dict(r) for r in rows]

    def decide_approval(self, item_id: str, decision: str, reviewer: str, note: str = "") -> dict | None:
        if decision not in {"approved", "rejected"}:
            raise ValueError("decision must be 'approved' or 'rejected'")
        decided_at = _now_iso()
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM approval_items WHERE id = ?", (item_id,)).fetchone()
            if not row:
                return None
            conn.execute(
                """
                UPDATE approval_items
                SET status = ?, reviewer = ?, note = ?, decided_at = ?
                WHERE id = ?
                """,
                (decision, reviewer.strip() or "Compliance Reviewer", note.strip(), decided_at, item_id),
            )
            conn.commit()
            updated = conn.execute("SELECT * FROM approval_items WHERE id = ?", (item_id,)).fetchone()
        self.append_event(
            f"approval_{decision}",
            {"id": item_id, "reviewer": reviewer.strip() or "Compliance Reviewer", "note": note.strip()[:200]},
        )
        return dict(updated)
