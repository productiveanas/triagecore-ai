# TriageCore AI — Policy Verification, Contradiction Detection & Audit Workbench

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
