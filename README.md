<p align="center">
  <img src="assets/cover.png" alt="TriageCore AI — AI policy checks backed by proof, not guesswork" width="100%" />
</p>

# TriageCore AI — Policy Verification, Contradiction Detection & Audit Workbench

[![CI](https://github.com/productiveanas/triagecore-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/productiveanas/triagecore-ai/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-2563EB.svg)](LICENSE)

**Check company policies and contracts against real sources. Catches conflicting rules, refuses to guess, and keeps a tamper-proof review log.**

> **The Problem It Solves:** Most AI chatbots guess confidently when they don't know the answer, and blindly quote outdated policies when a newer memo contradicts an older rulebook. For **compliance, legal, security, and operations teams**, one hallucinated or outdated policy answer can cause regulatory fines or costly mistakes. **TriageCore AI refuses to guess when evidence is missing, catches conflicting policy versions automatically, and seals every human decision in a tamper-evident audit log.**

---

## What TriageCore AI Does (In Plain English)

1. **Hybrid Search (`BM25` + Dense Vectors + `RRF`):** Searches across versioned company policies by combining exact keyword matching (Okapi `BM25`) with semantic similarity (`TF-IDF + TruncatedSVD` dense embeddings locally, or PostgreSQL `pgvector` in production) fused through **Reciprocal Rank Fusion (`RRF`)**.
2. **Automatic Contradiction Detection:** Flags when two revisions of a policy disagree on a **numeric rule** (e.g., *72 hours vs. 24 hours* breach notification, *90 days vs. 365 days* log retention, *\$5,000 vs. \$2,500* approval limit) or **obligation polarity** (e.g., *permitted vs. strictly prohibited*), highlighting the **controlling newer clause** over the superseded older one.
3. **Deterministic Abstention (Zero Guessing):** If a question falls outside the verified policy corpus (e.g., *"cryptocurrency payroll policy in Antarctica?"*), TriageCore AI **refuses to answer** instead of fabricating plausible rules.
4. **Human-in-the-Loop (HITL) Queue + Tamper-Evident SHA-256 Audit Log:** Whenever a policy conflict is found, it is routed into a keyboard-friendly approval queue (`j`/`k` navigate, `a` approve, `r` reject). Every query, conflict, and human decision is appended to a **SHA-256 hash-chained SQLite log** — editing even **1 byte** breaks the verification check immediately.
5. **Warm Archival Streaming Workbench (React 19 + TypeScript):** Live Server-Sent Events (`SSE`) compliance UI styled like a clean editorial redline desk (parchment canvas, serif typography, inline redline diffs, citation provenance scores, and live audit-chain status).

![TriageCore AI Archival Compliance Workbench](docs/workbench-preview.png)

---

## Real Verified Evaluation Results (`evals/run_evals.py`)

Measured directly across a **30-query labeled benchmark** (`evals/dataset.json`: 12 standard policy queries, 8 numeric/polarity contradiction queries, and 10 out-of-scope adversarial queries):

| Metric | Measured Result | Notes |
|---|---|---|
| **Hybrid RRF `Recall@5`** | **`100.0%`** (`MRR: 1.000`) | `p50: 8.39ms` · `p95: 12.28ms` |
| **Contradiction Detection F1** | **`100.0%`** (`TP=8, FP=0, FN=0`) | Precision `100.0%` · Recall `100.0%` |
| **Hallucination Refusal Accuracy** | **`100.0%`** (`10/10` ungrounded refused) | False abstention rate: **`0.0%`** (`0/20`) |
| **End-to-End Verification Latency** | **`p50: 6.88ms` · `p95: 25.93ms`** | `p99: 27.09ms` across all 30 queries |

> **Honest Note:** On this compact 26-clause policy corpus, `BM25-only`, `Vector-only`, and `Hybrid RRF` each score `Recall@5 = 1.0`. The hybrid fusion architecture is built in specifically so exact codes/IDs and paraphrased questions remain resilient as corpora scale into thousands of clauses (with [`migrations/001_pgvector.sql`](migrations/001_pgvector.sql) ready for PostgreSQL `pgvector`).

---

## Quick Start

### 1. Run Backend Tests & Evaluation Harness
```bash
pip install -r backend/requirements.txt
pytest -v backend/tests       # Includes 1-byte SHA-256 tamper test & SSE stream test
python evals/run_evals.py     # Prints metrics & saves evals/results.json
```

### 2. Run Locally (Two Terminals)
```bash
# Terminal 1 — FastAPI backend (http://127.0.0.1:8000)
uvicorn backend.app.main:app --reload --port 8000

# Terminal 2 — React 19 Workbench (http://127.0.0.1:5173)
cd frontend
npm install
npm test
npm run dev
```

### 3. Run Full Stack with `pgvector` (Docker Compose)
```bash
docker compose up --build
```

---

## How to Use TriageCore AI (By Role)

### 1. Compliance, Legal & Audit Teams (Workbench UI)
Once both terminals above are running, open **`http://127.0.0.1:5173`**:
1. **Ask a Policy Question:** Type *"What is the breach notification deadline?"* (or pick a suggested prompt) and press Enter.
2. **Watch Live Verification Stages:** The workbench streams real-time SSE stages (`retrieving` → `contradictions` → `flagged` or `verified`).
3. **Inspect Inline Redline Diffs:** When two revisions conflict (for example *72 hours* in an older policy vs. *24 hours* in a newer addendum), review the side-by-side redline showing which clause controls by effective date and exact citation scores.
4. **Test Refusal (Zero Guessing):** Ask an out-of-scope question like *"What is our cryptocurrency payroll policy in Antarctica?"* — TriageCore explicitly **abstains** rather than inventing a rule.
5. **Review the Approval Queue with Keyboard Shortcuts:**
   - `j` / `k` — move down / up through pending policy conflicts
   - `a` — approve the controlling clause and append your sign-off to the audit log
   - `r` — reject/escalate the conflict
   - `/` — jump straight to the question input
   - `Esc` — close the active drawer or dialog
6. **Confirm Tamper-Evidence:** Check the live **SHA-256 chain integrity badge** in the top bar; modifying even a single byte of `triagecore_audit.db` flips it invalid immediately.

### 2. Developers / Integrators

**Run grounded hybrid verification (`POST /api/v1/triage`):**
```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/triage \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What is the breach notification deadline?",
    "mode": "hybrid",
    "top_k": 5
  }'
```
Returns grounded answer, ranked `citations`, `grounding` metadata, any detected `contradictions`, and `abstained: false`. Switch `"mode"` to `"bm25"` or `"vector"` to compare retrieval modes.

**Stream live Server-Sent Events (`POST /api/v1/triage/stream`):**
```bash
curl -N -X POST http://127.0.0.1:8000/api/v1/triage/stream \
  -H "Content-Type: application/json" \
  -d '{"query":"What is the breach notification deadline?","mode":"hybrid","top_k":5}'
```
Emits typed SSE frames: `stage`, `retrieval`, `contradictions` (if conflicts exist), `result`, and `done`.

**Ingest a new versioned policy clause (`POST /api/v1/documents`):**
```bash
curl -i -X POST http://127.0.0.1:8000/api/v1/documents \
  -H "Content-Type: application/json" \
  -d '{
    "clause_id": "POL-2026-INC-99",
    "doc_id": "INC-ADDENDUM-2026",
    "title": "Incident Response Addendum",
    "version": "v3.0",
    "effective_date": "2026-12-01",
    "section": "4.2",
    "topic": "breach_notification",
    "text": "Critical security incidents must be reported to regulators within 12 hours of confirmation."
  }'
```
Expected response: `201 Created` with `{"ok": true, "clause": {...}, "total_indexed": 27}`.

**List pending conflicts & record a human decision:**
```bash
curl -s http://127.0.0.1:8000/api/v1/approvals

# Replace <ITEM_ID> with an id from the response above
curl -s -X POST http://127.0.0.1:8000/api/v1/approvals/<ITEM_ID>/decision \
  -H "Content-Type: application/json" \
  -d '{
    "decision": "approved",
    "reviewer": "Chief Compliance Officer",
    "note": "Confirmed newer effective date controls."
  }'
```

**Verify SHA-256 audit hash-chain integrity:**
```bash
curl -s http://127.0.0.1:8000/api/v1/audit/verify
```
Expected response: `{"valid": true, "checked": ..., ...}`.

### 3. DevOps / Platform / Self-Hosters
- **Database Path:** Set `TRIAGECORE_DB_PATH` (default: `data/triagecore_audit.db`) to mount persistent audit storage.
- **PostgreSQL + `pgvector` Production Stack:** Run `docker compose up --build` and apply [`migrations/001_pgvector.sql`](migrations/001_pgvector.sql) for production vector storage.
- **Health & Benchmark Endpoints:**
  - `GET /healthz` — returns `status`, `clauses_indexed`, `audit_chain_valid`, and `audit_entries`.
  - `GET /api/v1/evals/summary` — serves latest `evals/results.json` metrics.
  - `GET /api/v1/audit/chain?limit=50` — fetches recent chained audit events plus integrity check.

### 4. Reviewers / Hiring Managers (60-Second Check)
```bash
pytest -v backend/tests
python evals/run_evals.py
cd frontend && npm test && npm run build
```
Expected result: `6/6` backend tests pass (including 1-byte SHA-256 tamper detection & SSE streaming), `EVAL_GATE_PASSED` across 30 labeled queries, frontend Vitest green, and clean TypeScript/Vite build.

---

## Project Structure

```text
triagecore-ai/
├── backend/
│   ├── app/
│   │   ├── corpus.py           # 26 versioned compliance/SLA/security clauses
│   │   ├── retrieval.py        # Okapi BM25 + Dense Vector + RRF + pgvector adapter
│   │   ├── contradictions.py   # Numeric & polarity conflict detector (date precedence)
│   │   ├── audit.py            # SQLite HITL approval queue & SHA-256 hash chain
│   │   ├── verifier.py         # Grounded verification & deterministic abstention
│   │   └── main.py             # FastAPI + Server-Sent Events (/api/v1/triage/stream)
│   └── tests/test_triagecore.py
├── evals/
│   ├── dataset.json            # 30-query labeled benchmark (standard/conflict/adversarial)
│   ├── run_evals.py            # Automated CI evaluation gate
│   └── results.json            # Latest verified benchmark output
├── frontend/                   # React 19 + TypeScript + Vite archival redline workbench
├── migrations/001_pgvector.sql # Production PostgreSQL + pgvector schema
├── Dockerfile.backend
├── Dockerfile.frontend
├── docker-compose.yml
└── .github/workflows/ci.yml
```
