import React, { useCallback, useEffect, useRef, useState } from 'react';
import { FileCheck2, Search, ShieldAlert, ShieldCheck, ShieldX } from 'lucide-react';
import ApprovalQueue from './components/ApprovalQueue';
import ContradictionDiffCard from './components/ContradictionDiffCard';
import EvalMetricsBar from './components/EvalMetricsBar';
import type { ApprovalItem, ChainVerify, EvalSummary, TriageResult } from './types';

const API_BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/+$/, '');

const SAMPLE_QUERIES = [
  'SLA breach notification deadline for enterprise clients?',
  'Can employees back up work drafts to personal cloud storage?',
  'What is our cryptocurrency payroll policy in Antarctica?',
  'How often must TLS certificates and API secrets rotate?',
];

export default function App() {
  const inputRef = useRef<HTMLInputElement>(null);
  const [query, setQuery] = useState(SAMPLE_QUERIES[0]);
  const [mode, setMode] = useState<'hybrid' | 'bm25' | 'vector'>('hybrid');
  const [loading, setLoading] = useState(false);
  const [stageMsg, setStageMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [result, setResult] = useState<TriageResult | null>(null);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [chain, setChain] = useState<ChainVerify | null>(null);
  const [evalSummary, setEvalSummary] = useState<EvalSummary | null>(null);

  const refreshMeta = useCallback(async () => {
    try {
      const [aprRes, chRes] = await Promise.all([
        fetch(`${API_BASE}/api/v1/approvals`),
        fetch(`${API_BASE}/api/v1/audit/verify`),
      ]);
      if (aprRes.ok) {
        const d = await aprRes.json();
        setApprovals(d.approvals || []);
      }
      if (chRes.ok) setChain(await chRes.json());
    } catch {
      // backend may be offline during isolated render tests
    }
  }, []);

  useEffect(() => {
    refreshMeta();
    fetch(`${API_BASE}/api/v1/evals/summary`)
      .then(r => (r.ok ? r.json() : null))
      .then(d => {
        if (d) setEvalSummary(d);
      })
      .catch(() => {});
  }, [refreshMeta]);

  const runAudit = useCallback(
    async (text?: string) => {
      const q = (text ?? query).trim();
      if (!q) return;
      setLoading(true);
      setErrorMsg('');
      setStageMsg('Connecting to verification stream...');
      try {
        const res = await fetch(`${API_BASE}/api/v1/triage/stream`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ query: q, mode, top_k: 5 }),
        });
        if (!res.ok || !res.body) {
          throw new Error(`Server returned HTTP ${res.status}`);
        }
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const frames = buffer.split('\n\n');
          buffer = frames.pop() || '';
          for (const frame of frames) {
            const evMatch = frame.match(/^event:\s*(\S+)/m);
            const dataMatch = frame.match(/^data:\s*(.+)$/m);
            if (!evMatch || !dataMatch) continue;
            const evName = evMatch[1];
            const payload = JSON.parse(dataMatch[1]);
            if (evName === 'stage') setStageMsg(payload.message || '');
            if (evName === 'result') setResult(payload as TriageResult);
          }
        }
        await refreshMeta();
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : 'Unable to reach TriageCore AI backend.');
      } finally {
        setLoading(false);
      }
    },
    [query, mode, refreshMeta]
  );

  const handleDecision = useCallback(
    async (id: string, decision: 'approved' | 'rejected') => {
      try {
        const res = await fetch(`${API_BASE}/api/v1/approvals/${encodeURIComponent(id)}/decision`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            decision,
            reviewer: 'Compliance Reviewer',
            note: decision === 'approved' ? 'Verified newer controlling clause.' : 'Escalated for legal counsel.',
          }),
        });
        if (res.ok) await refreshMeta();
      } catch {
        setErrorMsg('Failed to record approval decision.');
      }
    },
    [refreshMeta]
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inInput = target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName);
      if (e.key === '/' && !inInput) {
        e.preventDefault();
        inputRef.current?.focus();
      } else if (e.key === 'Escape') {
        inputRef.current?.blur();
      } else if (!inInput && approvals.length > 0) {
        if (e.key === 'j') setSelectedIdx(i => Math.min(approvals.length - 1, i + 1));
        else if (e.key === 'k') setSelectedIdx(i => Math.max(0, i - 1));
        else if (e.key === 'a' && approvals[selectedIdx]?.status === 'pending') {
          handleDecision(approvals[selectedIdx].id, 'approved');
        } else if (e.key === 'r' && approvals[selectedIdx]?.status === 'pending') {
          handleDecision(approvals[selectedIdx].id, 'rejected');
        }
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [approvals, selectedIdx, handleDecision]);

  return (
    <div className="tc-shell">
      <header className="tc-header">
        <div>
          <div className="tc-kicker">TriageCore AI · Policy Verification &amp; Hybrid RAG</div>
          <h1 className="tc-title">Archival Compliance &amp; Contradiction Workbench</h1>
          <p className="tc-subtitle">
            Catches conflicting rules across policy versions, refuses to guess when evidence is missing, and seals every human decision in a tamper-evident SHA-256 audit log.
          </p>
        </div>
        <div className={`tc-chain-pill ${chain && !chain.valid ? 'is-broken' : ''}`} role="status">
          {chain?.valid !== false ? <ShieldCheck size={14} /> : <ShieldX size={14} />}
          <span>
            {chain ? (chain.valid ? `SHA-256 Chain Intact (${chain.checked} events)` : `CHAIN TAMPERED @ #${chain.broken_at}`) : 'Audit Chain Ready'}
          </span>
        </div>
      </header>

      <EvalMetricsBar summary={evalSummary} />

      <section className="tc-search-card">
        <form
          className="tc-search-row"
          onSubmit={e => {
            e.preventDefault();
            runAudit();
          }}
        >
          <input
            ref={inputRef}
            className="tc-input"
            aria-label="Policy verification query"
            placeholder="Ask a compliance, SLA, or security policy question (press / to focus)..."
            value={query}
            onChange={e => setQuery(e.target.value)}
          />
          <select
            className="tc-select"
            aria-label="Retrieval mode"
            value={mode}
            onChange={e => setMode(e.target.value as 'hybrid' | 'bm25' | 'vector')}
          >
            <option value="hybrid">Hybrid RRF</option>
            <option value="bm25">BM25 Only</option>
            <option value="vector">Dense Vector</option>
          </select>
          <button type="submit" className="tc-btn" disabled={loading}>
            <Search size={15} />
            <span>{loading ? 'Verifying...' : 'Verify Policy'}</span>
          </button>
        </form>

        <div className="tc-chips">
          <span style={{ fontSize: 11, fontFamily: 'var(--mono)', color: 'var(--ink-subtle)' }}>TRY:</span>
          {SAMPLE_QUERIES.map(sq => (
            <button
              key={sq}
              type="button"
              className="tc-chip"
              onClick={() => {
                setQuery(sq);
                runAudit(sq);
              }}
            >
              {sq}
            </button>
          ))}
        </div>

        {stageMsg ? (
          <div className="tc-stream-bar" role="status">
            <FileCheck2 size={13} color="var(--emerald)" />
            <span>{stageMsg}</span>
            {result ? <span style={{ marginLeft: 'auto' }}>{result.latency_ms.toFixed(2)} ms · {result.mode.toUpperCase()}</span> : null}
          </div>
        ) : null}
        {errorMsg ? (
          <div className="tc-callout" style={{ marginTop: 10 }}>
            <ShieldAlert size={16} />
            <span>{errorMsg}</span>
          </div>
        ) : null}
      </section>

      <div className="tc-grid">
        <div>
          <div className="tc-card">
            <div className="tc-card-head">
              <span className="tc-card-title">Verified Finding</span>
              {result ? (
                <span className={`tc-badge ${result.abstained ? 'pending' : result.contradictions.length ? 'rejected' : 'approved'}`}>
                  {result.abstained
                    ? 'Abstained · Ungrounded'
                    : result.contradictions.length
                      ? `${result.contradictions.length} Conflict Found`
                      : 'Verified · No Conflict'}
                </span>
              ) : null}
            </div>
            {!result ? (
              <p style={{ fontSize: 14, color: 'var(--ink-muted)' }}>
                Select a sample question above or type your own to run a live streaming verification audit with full citation provenance and contradiction redlines.
              </p>
            ) : result.abstained ? (
              <div className="tc-callout">
                <ShieldAlert size={18} style={{ flexShrink: 0, marginTop: 2 }} />
                <div>
                  <strong style={{ display: 'block', marginBottom: 3 }}>Deterministic Abstention (Zero Hallucination)</strong>
                  <span>{result.answer}</span>
                </div>
              </div>
            ) : (
              <>
                <p className="tc-answer">{result.answer}</p>
                {result.contradictions.map(cf => (
                  <ContradictionDiffCard key={`${cf.controlling_clause_id}-${cf.superseded_clause_id}`} item={cf} />
                ))}
              </>
            )}
          </div>

          <ApprovalQueue
            items={approvals}
            selectedIndex={selectedIdx}
            onSelect={setSelectedIdx}
            onDecision={handleDecision}
          />
        </div>

        <aside className="tc-card" aria-label="Retrieved source clauses">
          <div className="tc-card-head">
            <span className="tc-card-title">Citation Provenance ({result?.citations.length || 0})</span>
            {result ? (
              <span style={{ fontFamily: 'var(--mono)', fontSize: 10.5, color: 'var(--ink-subtle)' }}>
                BM25 {result.grounding.top_bm25} · Vec {result.grounding.top_vector}
              </span>
            ) : null}
          </div>
          {!result?.citations.length ? (
            <p style={{ fontSize: 13, color: 'var(--ink-muted)' }}>
              Retrieved policy clauses will appear here with exact BM25, Dense Vector, and Reciprocal Rank Fusion scores.
            </p>
          ) : (
            result.citations.map(hit => (
              <article key={hit.clause_id} className="tc-hit">
                <div className="tc-doc-tag" style={{ color: 'var(--ink)' }}>
                  <span>
                    {hit.doc_id} §{hit.section} ({hit.version})
                  </span>
                  <span style={{ color: 'var(--ink-subtle)' }}>{hit.effective_date}</span>
                </div>
                <p style={{ fontSize: 12.5, color: 'var(--ink-muted)' }}>{hit.text}</p>
                <div className="tc-hit-scores">
                  <span>RRF: {hit.rrf_score.toFixed(4)}</span>
                  <span>BM25: {hit.bm25_score.toFixed(2)} (#{hit.bm25_rank})</span>
                  <span>Vec: {hit.vector_score.toFixed(2)} (#{hit.vector_rank})</span>
                </div>
              </article>
            ))
          )}
        </aside>
      </div>
    </div>
  );
}
