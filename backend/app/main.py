"""TriageCore AI HTTP & Server-Sent Events (SSE) API."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .audit import AuditStore
from .corpus import DEFAULT_CLAUSES, PolicyClause
from .retrieval import HybridRetriever
from .verifier import run_triage

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_DB = Path(os.getenv("TRIAGECORE_DB_PATH", str(ROOT_DIR / "data" / "triagecore_audit.db")))
EVAL_RESULTS_PATH = ROOT_DIR / "evals" / "results.json"

app = FastAPI(
    title="TriageCore AI — Policy Verification & Hybrid RAG API",
    version="1.0.0",
    description="Hybrid BM25 + dense-vector policy verification, contradiction detection, deterministic abstention, and SHA-256 tamper-evident audit logging.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

retriever = HybridRetriever(DEFAULT_CLAUSES)
audit_store = AuditStore(DEFAULT_DB)


class TriageRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=500)
    mode: Literal["hybrid", "bm25", "vector"] = "hybrid"
    top_k: int = Field(default=5, ge=1, le=10)


class DocumentCreateRequest(BaseModel):
    clause_id: str = Field(..., min_length=3, max_length=64)
    doc_id: str = Field(..., min_length=2, max_length=64)
    title: str = Field(..., min_length=3, max_length=160)
    version: str = Field(default="v1.0", max_length=20)
    effective_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    section: str = Field(..., min_length=1, max_length=24)
    topic: str = Field(..., min_length=2, max_length=64)
    text: str = Field(..., min_length=15, max_length=2000)


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    reviewer: str = Field(default="Compliance Officer", max_length=80)
    note: str = Field(default="", max_length=300)


@app.get("/healthz")
def healthz() -> dict:
    chain = audit_store.verify_chain()
    return {
        "status": "ok",
        "clauses_indexed": len(retriever.clauses),
        "audit_chain_valid": chain["valid"],
        "audit_entries": chain["checked"],
    }


@app.get("/api/v1/documents")
def list_documents() -> dict:
    return {"count": len(retriever.clauses), "documents": [c.to_dict() for c in retriever.clauses]}


@app.post("/api/v1/documents", status_code=201)
def add_document(req: DocumentCreateRequest) -> dict:
    if any(c.clause_id == req.clause_id for c in retriever.clauses):
        raise HTTPException(status_code=409, detail=f"clause_id '{req.clause_id}' already exists.")
    clause = PolicyClause(**req.model_dump())
    retriever.add_clause(clause)
    audit_store.append_event("clause_ingested", {"clause_id": clause.clause_id, "topic": clause.topic})
    return {"ok": True, "clause": clause.to_dict(), "total_indexed": len(retriever.clauses)}


@app.post("/api/v1/triage")
def triage(req: TriageRequest) -> dict:
    return run_triage(req.query, retriever, audit_store, top_k=req.top_k, mode=req.mode)


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@app.post("/api/v1/triage/stream")
async def triage_stream(req: TriageRequest) -> StreamingResponse:
    def generator():
        yield _sse("stage", {"stage": "retrieving", "message": f"Searching policy corpus using {req.mode.upper()} retrieval..."})
        result = run_triage(req.query, retriever, audit_store, top_k=req.top_k, mode=req.mode)
        yield _sse("retrieval", {"citations": result["citations"], "grounding": result["grounding"]})
        if result["abstained"]:
            yield _sse("stage", {"stage": "abstaining", "message": "No grounded clause found — refusing to hallucinate."})
        elif result["contradictions"]:
            yield _sse(
                "contradictions",
                {"count": len(result["contradictions"]), "contradictions": result["contradictions"]},
            )
            yield _sse("stage", {"stage": "flagged", "message": "Policy conflict flagged for human approval."})
        else:
            yield _sse("stage", {"stage": "verified", "message": "Answer verified directly against controlling clause."})
        yield _sse("result", result)
        yield _sse("done", {"ok": True})

    return StreamingResponse(
        generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@app.get("/api/v1/approvals")
def list_approvals() -> dict:
    items = audit_store.list_approvals()
    return {"count": len(items), "approvals": items}


@app.post("/api/v1/approvals/{item_id}/decision")
def decide_approval(item_id: str, req: ApprovalDecisionRequest) -> dict:
    updated = audit_store.decide_approval(item_id, req.decision, req.reviewer, req.note)
    if not updated:
        raise HTTPException(status_code=404, detail="Approval item not found.")
    return {"ok": True, "approval": updated, "audit_chain": audit_store.verify_chain()}


@app.get("/api/v1/audit/chain")
def get_audit_chain(limit: int = 50) -> dict:
    return {"entries": audit_store.list_chain(limit=limit), "integrity": audit_store.verify_chain()}


@app.get("/api/v1/audit/verify")
def verify_audit_chain() -> dict:
    return audit_store.verify_chain()


@app.get("/api/v1/evals/summary")
def get_eval_summary() -> dict:
    if not EVAL_RESULTS_PATH.exists():
        return {"available": False, "message": "Run evals/run_evals.py to generate benchmark results."}
    return {"available": True, **json.loads(EVAL_RESULTS_PATH.read_text(encoding="utf-8"))}
