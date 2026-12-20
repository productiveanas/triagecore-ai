"""Hybrid retrieval engine combining Okapi BM25 + L2-normalized dense embeddings + RRF.

Runs zero-dependency locally using scikit-learn TF-IDF + TruncatedSVD embeddings and
includes a clean PgVectorAdapter stub aligned with migrations/001_pgvector.sql.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from .corpus import PolicyClause

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does", "for",
    "from", "how", "i", "in", "into", "is", "it", "long", "me", "my", "of", "on",
    "or", "our", "should", "tell", "that", "the", "their", "them", "they", "this",
    "to", "us", "was", "we", "were", "what", "when", "where", "which", "who",
    "why", "will", "with", "would", "you", "your", "must", "any", "all",
}


def tokenize(text: str) -> list[str]:
    raw = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for tok in raw:
        if tok in STOPWORDS or len(tok) <= 1:
            continue
        # Light suffix normalization for better lexical recall
        if len(tok) > 5 and tok.endswith("ing"):
            tok = tok[:-3]
        elif len(tok) > 4 and tok.endswith("ed"):
            tok = tok[:-2]
        elif len(tok) > 4 and tok.endswith("s") and not tok.endswith("ss"):
            tok = tok[:-1]
        out.append(tok)
    return out


@dataclass
class RetrievalHit:
    clause: PolicyClause
    score: float
    bm25_score: float
    vector_score: float
    rrf_score: float
    bm25_rank: int
    vector_rank: int

    def to_dict(self) -> dict:
        d = self.clause.to_dict()
        d.update({
            "score": round(self.score, 5),
            "bm25_score": round(self.bm25_score, 4),
            "vector_score": round(self.vector_score, 4),
            "rrf_score": round(self.rrf_score, 5),
            "bm25_rank": self.bm25_rank,
            "vector_rank": self.vector_rank,
        })
        return d


class BM25Index:
    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_tokens: list[list[str]] = []
        self.doc_lens: list[int] = []
        self.avgdl: float = 0.0
        self.df: Counter[str] = Counter()
        self.tf: list[Counter[str]] = []

    def fit(self, texts: list[str]) -> None:
        self.doc_tokens = [tokenize(t) for t in texts]
        self.doc_lens = [len(toks) for toks in self.doc_tokens]
        self.avgdl = (sum(self.doc_lens) / len(self.doc_lens)) if self.doc_lens else 1.0
        self.df = Counter()
        self.tf = []
        for toks in self.doc_tokens:
            counts = Counter(toks)
            self.tf.append(counts)
            for term in counts:
                self.df[term] += 1

    def score_all(self, query: str) -> np.ndarray:
        n_docs = len(self.doc_tokens)
        if n_docs == 0:
            return np.zeros(0, dtype=np.float64)
        q_tokens = tokenize(query)
        scores = np.zeros(n_docs, dtype=np.float64)
        for qt in q_tokens:
            df = self.df.get(qt, 0)
            if df == 0:
                continue
            idf = math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))
            for i in range(n_docs):
                f = self.tf[i].get(qt, 0)
                if f == 0:
                    continue
                denom = f + self.k1 * (1.0 - self.b + self.b * (self.doc_lens[i] / max(self.avgdl, 1e-6)))
                scores[i] += idf * (f * (self.k1 + 1.0)) / denom
        return scores


class DenseVectorIndex:
    """Compact dense semantic embeddings via character/word TF-IDF + SVD + L2 norm."""

    def __init__(self, n_components: int = 24) -> None:
        self.n_components = n_components
        self.vectorizer = TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            sublinear_tf=True,
            analyzer="word",
            stop_words="english",
        )
        self.char_vectorizer = TfidfVectorizer(
            lowercase=True,
            analyzer="char_wb",
            ngram_range=(3, 5),
            sublinear_tf=True,
        )
        self.svd: TruncatedSVD | None = None
        self.embeddings: np.ndarray | None = None

    def fit(self, texts: list[str]) -> None:
        if not texts:
            self.embeddings = np.zeros((0, 1), dtype=np.float64)
            return
        w_mat = self.vectorizer.fit_transform(texts)
        c_mat = self.char_vectorizer.fit_transform(texts)
        from scipy.sparse import hstack

        combo = hstack([w_mat, c_mat * 0.65]).tocsr()
        max_comp = min(self.n_components, combo.shape[0] - 1, combo.shape[1] - 1)
        if max_comp >= 2:
            self.svd = TruncatedSVD(n_components=max_comp, random_state=42)
            dense = self.svd.fit_transform(combo)
            self.embeddings = normalize(dense, norm="l2")
        else:
            self.svd = None
            self.embeddings = normalize(combo.toarray(), norm="l2")

    def score_all(self, query: str) -> np.ndarray:
        if self.embeddings is None or self.embeddings.shape[0] == 0:
            return np.zeros(0, dtype=np.float64)
        from scipy.sparse import hstack

        w_q = self.vectorizer.transform([query])
        c_q = self.char_vectorizer.transform([query])
        q_combo = hstack([w_q, c_q * 0.65]).tocsr()
        if self.svd is not None:
            q_dense = self.svd.transform(q_combo)
        else:
            q_dense = q_combo.toarray()
        q_norm = normalize(q_dense, norm="l2")
        sims = (self.embeddings @ q_norm.T).ravel()
        return np.clip(sims, 0.0, 1.0)


class HybridRetriever:
    """Combines BM25 lexical search + dense vector cosine search using Reciprocal Rank Fusion."""

    def __init__(self, clauses: list[PolicyClause], rrf_k: int = 60) -> None:
        self.rrf_k = rrf_k
        self.clauses: list[PolicyClause] = []
        self.bm25 = BM25Index()
        self.dense = DenseVectorIndex()
        self.reindex(clauses)

    def _index_text(self, c: PolicyClause) -> str:
        return f"{c.title} {c.topic.replace('_', ' ')} section {c.section} {c.text}"

    def reindex(self, clauses: list[PolicyClause]) -> None:
        self.clauses = list(clauses)
        corpus_texts = [self._index_text(c) for c in self.clauses]
        self.bm25.fit(corpus_texts)
        self.dense.fit(corpus_texts)

    def add_clause(self, clause: PolicyClause) -> None:
        self.clauses.append(clause)
        self.reindex(self.clauses)

    def search(self, query: str, top_k: int = 5, mode: str = "hybrid") -> list[RetrievalHit]:
        n = len(self.clauses)
        if n == 0:
            return []
        bm25_scores = self.bm25.score_all(query)
        vec_scores = self.dense.score_all(query)

        bm25_order = np.argsort(-bm25_scores, kind="mergesort")
        vec_order = np.argsort(-vec_scores, kind="mergesort")
        bm25_ranks = {int(idx): rank + 1 for rank, idx in enumerate(bm25_order)}
        vec_ranks = {int(idx): rank + 1 for rank, idx in enumerate(vec_order)}

        hits: list[RetrievalHit] = []
        for i, clause in enumerate(self.clauses):
            b_rank = bm25_ranks[i]
            v_rank = vec_ranks[i]
            rrf = (1.0 / (self.rrf_k + b_rank)) + (1.0 / (self.rrf_k + v_rank))
            if mode == "bm25":
                primary = float(bm25_scores[i])
            elif mode == "vector":
                primary = float(vec_scores[i])
            else:
                primary = float(rrf)
            hits.append(
                RetrievalHit(
                    clause=clause,
                    score=primary,
                    bm25_score=float(bm25_scores[i]),
                    vector_score=float(vec_scores[i]),
                    rrf_score=float(rrf),
                    bm25_rank=b_rank,
                    vector_rank=v_rank,
                )
            )
        hits.sort(key=lambda h: (h.score, h.bm25_score, h.vector_score), reverse=True)
        return hits[: max(1, min(top_k, n))]


class PgVectorAdapter:
    """Production PostgreSQL + pgvector query template aligned with migrations/001_pgvector.sql."""

    HYBRID_SQL = """
    WITH lexical AS (
      SELECT clause_id, ROW_NUMBER() OVER (ORDER BY ts_rank_cd(tsv, plainto_tsquery('english', %s)) DESC) AS r_lex
      FROM policy_clauses
      WHERE tsv @@ plainto_tsquery('english', %s)
      LIMIT 25
    ),
    semantic AS (
      SELECT clause_id, ROW_NUMBER() OVER (ORDER BY embedding <=> %s::vector) AS r_vec
      FROM policy_clauses
      LIMIT 25
    )
    SELECT c.clause_id, c.doc_id, c.title, c.version, c.effective_date, c.section, c.topic, c.text,
           COALESCE(1.0 / (60 + l.r_lex), 0) + COALESCE(1.0 / (60 + s.r_vec), 0) AS rrf_score
    FROM policy_clauses c
    LEFT JOIN lexical l ON l.clause_id = c.clause_id
    LEFT JOIN semantic s ON s.clause_id = c.clause_id
    WHERE l.clause_id IS NOT NULL OR s.clause_id IS NOT NULL
    ORDER BY rrf_score DESC
    LIMIT %s;
    """
