export interface CitationHit {
  clause_id: string;
  doc_id: string;
  title: string;
  version: string;
  effective_date: string;
  section: string;
  topic: string;
  text: string;
  score: number;
  bm25_score: number;
  vector_score: number;
  rrf_score: number;
  bm25_rank: number;
  vector_rank: number;
}

export interface Contradiction {
  topic: string;
  conflict_type: 'numeric_conflict' | 'polarity_conflict';
  severity: 'high' | 'critical';
  summary: string;
  controlling_clause_id: string;
  controlling_doc: string;
  controlling_date: string;
  controlling_highlight: string;
  controlling_text: string;
  superseded_clause_id: string;
  superseded_doc: string;
  superseded_date: string;
  superseded_highlight: string;
  superseded_text: string;
}

export interface ApprovalItem {
  id: string;
  query: string;
  topic: string;
  summary: string;
  severity: string;
  controlling_doc: string;
  superseded_doc: string;
  status: 'pending' | 'approved' | 'rejected';
  reviewer: string | null;
  note: string | null;
  created_at: string;
  decided_at: string | null;
}

export interface TriageResult {
  query: string;
  mode: 'hybrid' | 'bm25' | 'vector';
  abstained: boolean;
  confidence: number;
  answer: string;
  citations: CitationHit[];
  contradictions: Contradiction[];
  approvals_created: ApprovalItem[];
  latency_ms: number;
  grounding: { top_bm25: number; top_vector: number };
}

export interface EvalSummary {
  available: boolean;
  dataset_size?: number;
  retrieval?: Record<'bm25' | 'vector' | 'hybrid', { recall_at_5: number; mrr: number; p50_ms: number; p95_ms: number }>;
  contradiction_detection?: { precision: number; recall: number; f1: number; tp: number; fp: number; fn: number };
  grounding_safety?: { refusal_accuracy: number; false_abstention_rate: number };
  e2e_latency_ms?: { p50: number; p95: number; p99: number };
}

export interface ChainVerify {
  valid: boolean;
  checked: number;
  broken_at: number | null;
  head_hash?: string;
}
