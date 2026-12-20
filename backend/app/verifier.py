"""Grounded verification, citation synthesis, and deterministic abstention engine."""
from __future__ import annotations

import time

from .audit import AuditStore
from .contradictions import detect_contradictions
from .retrieval import HybridRetriever, tokenize

MIN_BM25_GROUNDED = 1.65
MIN_VECTOR_GROUNDED = 0.52
GENERIC_GROUNDING_WORDS = {
    "policy", "policie", "standard", "rule", "guideline", "guide", "handbook",
    "circular", "addendum", "agreement", "document", "clause", "section",
    "company", "employee", "engineer", "team", "workforce", "office", "internal",
    "require", "allow", "permit", "approve", "apply", "receiv", "need", "report",
    "deadline", "requirement", "process", "system", "data", "service", "production",
}


def _has_grounding(query: str, hits: list) -> tuple[bool, float, float]:
    if not hits:
        return False, 0.0, 0.0
    q_tokens = set(tokenize(query))
    substantive_q = {t for t in q_tokens if t not in GENERIC_GROUNDING_WORDS} or q_tokens
    top_bm25 = max(h.bm25_score for h in hits)
    top_vec = max(h.vector_score for h in hits)
    top_doc_tokens = set(tokenize(f"{hits[0].clause.title} {hits[0].clause.topic.replace('_', ' ')} {hits[0].clause.text}"))
    overlap = len(substantive_q & top_doc_tokens)
    overlap_ratio = overlap / max(len(substantive_q), 1)
    if overlap == 0:
        return False, top_bm25, top_vec
    if top_bm25 >= MIN_BM25_GROUNDED and (overlap >= 2 or (overlap == 1 and overlap_ratio >= 0.5 and top_bm25 >= 2.6)):
        return True, top_bm25, top_vec
    if top_vec >= MIN_VECTOR_GROUNDED and overlap >= 2:
        return True, top_bm25, top_vec
    if top_bm25 >= 2.8 and overlap >= 2:
        return True, top_bm25, top_vec
    return False, top_bm25, top_vec


def run_triage(
    query: str,
    retriever: HybridRetriever,
    audit: AuditStore | None = None,
    *,
    top_k: int = 5,
    mode: str = "hybrid",
    create_approvals: bool = True,
) -> dict:
    t0 = time.perf_counter()
    clean_q = query.strip()
    hits = retriever.search(clean_q, top_k=top_k, mode=mode)
    grounded, top_bm25, top_vec = _has_grounding(clean_q, hits)

    if not grounded:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        result = {
            "query": clean_q,
            "mode": mode,
            "abstained": True,
            "confidence": round(min(0.35, top_vec * 0.5), 3),
            "answer": (
                "Insufficient evidence in the verified policy corpus to answer this safely. "
                "TriageCore AI refuses to guess when no authoritative clause supports the question."
            ),
            "citations": [h.to_dict() for h in hits[:3]],
            "contradictions": [],
            "approvals_created": [],
            "latency_ms": round(elapsed_ms, 2),
            "grounding": {"top_bm25": round(top_bm25, 3), "top_vector": round(top_vec, 3)},
        }
        if audit is not None:
            audit.append_event("triage_abstained", {"query": clean_q[:140], "mode": mode})
        return result

    top_topics = {hits[0].clause.topic}
    if len(hits) > 1 and hits[1].score >= hits[0].score * 0.92 and hits[1].bm25_score >= hits[0].bm25_score * 0.8:
        top_topics.add(hits[1].clause.topic)
    expanded_for_conflicts = [c for c in retriever.clauses if c.topic in top_topics]

    conflicts = detect_contradictions(expanded_for_conflicts)
    approvals_created = []
    if conflicts:
        primary = conflicts[0]
        answer = (
            f"Policy conflict detected on {primary.topic.replace('_', ' ')}. "
            f"Under the newer controlling clause [{primary.controlling_doc}] (effective {primary.controlling_date}): "
            f"{primary.controlling_text} "
            f"Note: Older clause [{primary.superseded_doc}] (effective {primary.superseded_date}) is superseded and flagged for human review."
        )
        if audit is not None and create_approvals:
            for cf in conflicts:
                item = audit.create_approval_if_needed(
                    query=clean_q,
                    topic=cf.topic,
                    summary=cf.summary,
                    severity=cf.severity,
                    controlling_doc=cf.controlling_doc,
                    superseded_doc=cf.superseded_doc,
                )
                approvals_created.append(item)
    else:
        lead = hits[0].clause
        answer = f"Per [{lead.doc_id} §{lead.section}] (effective {lead.effective_date}): {lead.text}"

    # Ensure both sides of any detected conflict appear in the returned citations list
    cit_ids = {h.clause.clause_id for h in hits}
    extra_citations = []
    for cf in conflicts:
        for cid in (cf.controlling_clause_id, cf.superseded_clause_id):
            if cid not in cit_ids:
                for c in retriever.clauses:
                    if c.clause_id == cid:
                        cit_ids.add(cid)
                        extra_citations.append({
                            **c.to_dict(),
                            "score": 0.0,
                            "bm25_score": 0.0,
                            "vector_score": 0.0,
                            "rrf_score": 0.0,
                            "bm25_rank": 0,
                            "vector_rank": 0,
                        })
                        break

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if audit is not None:
        audit.append_event(
            "triage_verified",
            {
                "query": clean_q[:140],
                "mode": mode,
                "contradictions": len(conflicts),
                "top_clause": hits[0].clause.clause_id,
            },
        )
    return {
        "query": clean_q,
        "mode": mode,
        "abstained": False,
        "confidence": round(min(0.99, 0.55 + top_vec * 0.45), 3),
        "answer": answer,
        "citations": [h.to_dict() for h in hits] + extra_citations,
        "contradictions": [c.to_dict() for c in conflicts],
        "approvals_created": approvals_created,
        "latency_ms": round(elapsed_ms, 2),
        "grounding": {"top_bm25": round(top_bm25, 3), "top_vector": round(top_vec, 3)},
    }
