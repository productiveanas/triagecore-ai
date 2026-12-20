"""Comprehensive unit, tamper-evidence, contradiction, abstention, and SSE tests."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

from app.audit import AuditStore  # noqa: E402
from app.corpus import DEFAULT_CLAUSES  # noqa: E402
from app.main import app  # noqa: E402
from app.retrieval import HybridRetriever  # noqa: E402
from app.verifier import run_triage  # noqa: E402


def test_hybrid_retrieval_and_numeric_contradiction(tmp_path: Path) -> None:
    ret = HybridRetriever(DEFAULT_CLAUSES)
    audit = AuditStore(tmp_path / "audit.db")
    res = run_triage("What is our SLA breach notification deadline?", ret, audit, mode="hybrid")
    assert res["abstained"] is False
    assert len(res["contradictions"]) == 1
    cf = res["contradictions"][0]
    assert cf["conflict_type"] == "numeric_conflict"
    assert cf["controlling_clause_id"] == "SEC-2026-2.3"
    assert cf["superseded_clause_id"] == "SLA-2024-4.1"
    assert "24 hours" in res["answer"]


def test_polarity_contradiction_personal_cloud() -> None:
    ret = HybridRetriever(DEFAULT_CLAUSES)
    res = run_triage("Are employees allowed to sync work drafts to personal cloud storage?", ret, mode="hybrid")
    assert res["abstained"] is False
    assert any(c["conflict_type"] == "polarity_conflict" for c in res["contradictions"])
    assert res["contradictions"][0]["controlling_clause_id"] == "DLP-2025-7.4"


def test_deterministic_abstention_on_ungrounded_query() -> None:
    ret = HybridRetriever(DEFAULT_CLAUSES)
    res = run_triage("What is our cryptocurrency payroll policy in Antarctica?", ret, mode="hybrid")
    assert res["abstained"] is True
    assert "Refuses" in res["answer"] or "refuses" in res["answer"]


def test_audit_chain_detects_single_byte_tamper(tmp_path: Path) -> None:
    db_file = tmp_path / "tamper.db"
    store = AuditStore(db_file)
    store.append_event("triage_verified", {"query": "SLA deadline?", "contradictions": 1})
    store.append_event("approval_approved", {"id": "apr_1", "reviewer": "Lead Auditor"})
    assert store.verify_chain()["valid"] is True

    # Tamper with 1 byte of payload_json directly in SQLite
    with sqlite3.connect(str(db_file)) as conn:
        conn.execute("UPDATE audit_chain SET payload_json = replace(payload_json, '1', '9') WHERE seq = 1")
        conn.commit()
    check = store.verify_chain()
    assert check["valid"] is False
    assert check["broken_at"] == 1


def test_hitl_approval_and_sse_stream_endpoint() -> None:
    client = TestClient(app)
    with client.stream("POST", "/api/v1/triage/stream", json={"query": "vendor payout dual sign-off threshold?"}) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())
    assert "event: retrieval" in body
    assert "event: contradictions" in body
    assert "event: result" in body
    assert "event: done" in body

    approvals = client.get("/api/v1/approvals").json()["approvals"]
    assert len(approvals) >= 1
    first_id = approvals[0]["id"]
    dec = client.post(
        f"/api/v1/approvals/{first_id}/decision",
        json={"decision": "approved", "reviewer": "Jane Auditor", "note": "Confirmed newer circular applies"},
    )
    assert dec.status_code == 200
    assert dec.json()["approval"]["status"] == "approved"
    assert dec.json()["audit_chain"]["valid"] is True


def test_dynamic_clause_ingestion_endpoint() -> None:
    client = TestClient(app)
    payload = {
        "clause_id": "TEST-2026-9.9",
        "doc_id": "TEST-DOC-2026",
        "title": "Biometric Badge Policy",
        "version": "v1.0",
        "effective_date": "2026-06-01",
        "section": "9.9",
        "topic": "office_badge_policy",
        "text": "Contractors visiting server rooms must wear temporary visitor badges escorted by security staff.",
    }
    r = client.post("/api/v1/documents", json=payload)
    assert r.status_code in (201, 409)
    q = client.post("/api/v1/triage", json={"query": "What badge rules apply to contractors visiting server rooms?"})
    assert q.status_code == 200
    data = q.json()
    assert data["abstained"] is False
    assert data["citations"][0]["clause_id"] == "TEST-2026-9.9"
