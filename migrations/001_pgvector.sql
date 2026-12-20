CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS policy_clauses (
    clause_id      TEXT PRIMARY KEY,
    doc_id         TEXT NOT NULL,
    title          TEXT NOT NULL,
    version        TEXT NOT NULL,
    effective_date DATE NOT NULL,
    section        TEXT NOT NULL,
    topic          TEXT NOT NULL,
    text           TEXT NOT NULL,
    tsv            TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', title || ' ' || topic || ' ' || text)) STORED,
    embedding      VECTOR(24)
);

CREATE INDEX IF NOT EXISTS idx_policy_clauses_tsv ON policy_clauses USING GIN (tsv);
CREATE INDEX IF NOT EXISTS idx_policy_clauses_embedding ON policy_clauses USING ivfflat (embedding vector_cosine_ops) WITH (lists = 10);
CREATE INDEX IF NOT EXISTS idx_policy_clauses_topic ON policy_clauses (topic, effective_date DESC);
