import React from 'react';
import type { EvalSummary } from '../types';

export default function EvalMetricsBar({ summary }: { summary: EvalSummary | null }) {
  if (!summary?.available || !summary.retrieval || !summary.contradiction_detection || !summary.grounding_safety) {
    return null;
  }
  const h = summary.retrieval.hybrid;
  const b = summary.retrieval.bm25;
  const pct = (n: number) => `${Math.round(n * 1000) / 10}%`;

  return (
    <section className="tc-eval-strip" aria-label="Verified evaluation benchmark scorecard">
      <div className="tc-stat">
        <div className="tc-stat-label">Hybrid RRF Recall@5</div>
        <div className="tc-stat-val">{pct(h.recall_at_5)}</div>
        <div className="tc-stat-sub">BM25-only: {pct(b.recall_at_5)} · MRR: {h.mrr.toFixed(3)}</div>
      </div>
      <div className="tc-stat">
        <div className="tc-stat-label">Contradiction F1</div>
        <div className="tc-stat-val">{pct(summary.contradiction_detection.f1)}</div>
        <div className="tc-stat-sub">
          P: {pct(summary.contradiction_detection.precision)} · R: {pct(summary.contradiction_detection.recall)}
        </div>
      </div>
      <div className="tc-stat">
        <div className="tc-stat-label">Refusal Accuracy</div>
        <div className="tc-stat-val">{pct(summary.grounding_safety.refusal_accuracy)}</div>
        <div className="tc-stat-sub">
          False abstain: {pct(summary.grounding_safety.false_abstention_rate)}
        </div>
      </div>
      <div className="tc-stat">
        <div className="tc-stat-label">E2E Verify Latency</div>
        <div className="tc-stat-val">{summary.e2e_latency_ms?.p95.toFixed(1)} ms</div>
        <div className="tc-stat-sub">p95 over {summary.dataset_size} labeled queries</div>
      </div>
    </section>
  );
}
