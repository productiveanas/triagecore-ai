import React from 'react';
import { Check, X } from 'lucide-react';
import type { ApprovalItem } from '../types';

interface Props {
  items: ApprovalItem[];
  selectedIndex: number;
  onSelect: (idx: number) => void;
  onDecision: (id: string, decision: 'approved' | 'rejected') => void;
}

export default function ApprovalQueue({ items, selectedIndex, onSelect, onDecision }: Props) {
  return (
    <div className="tc-card">
      <div className="tc-card-head">
        <span className="tc-card-title">Human-in-the-Loop Approval Queue ({items.length})</span>
        <span style={{ fontSize: 11, color: 'var(--ink-subtle)' }}>
          <span className="tc-kbd">j</span>/<span className="tc-kbd">k</span> move · <span className="tc-kbd">a</span> approve ·{' '}
          <span className="tc-kbd">r</span> reject
        </span>
      </div>
      {items.length === 0 ? (
        <p style={{ fontSize: 13, color: 'var(--ink-muted)' }}>
          No conflicts queued yet. Run a policy query with conflicting versions (e.g., SLA breach deadline or personal cloud sync) to flag an item here.
        </p>
      ) : (
        items.map((item, idx) => (
          <div
            key={item.id}
            className={`tc-approval-row ${idx === selectedIndex ? 'is-selected' : ''}`}
            onClick={() => onSelect(idx)}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, marginBottom: 4 }}>
              <span style={{ fontFamily: 'var(--mono)', fontSize: 11, fontWeight: 600 }}>
                {item.topic.replace(/_/g, ' ').toUpperCase()}
              </span>
              <span className={`tc-badge ${item.status}`}>{item.status}</span>
            </div>
            <p style={{ fontSize: 12.5, color: 'var(--ink-muted)', marginBottom: 7 }}>{item.summary}</p>
            {item.status === 'pending' ? (
              <div style={{ display: 'flex', gap: 6 }}>
                <button
                  type="button"
                  className="tc-btn-ghost is-approve"
                  onClick={e => {
                    e.stopPropagation();
                    onDecision(item.id, 'approved');
                  }}
                >
                  <Check size={12} style={{ verticalAlign: '-2px', marginRight: 3 }} /> Approve Controlling
                </button>
                <button
                  type="button"
                  className="tc-btn-ghost is-reject"
                  onClick={e => {
                    e.stopPropagation();
                    onDecision(item.id, 'rejected');
                  }}
                >
                  <X size={12} style={{ verticalAlign: '-2px', marginRight: 3 }} /> Reject
                </button>
              </div>
            ) : (
              <div style={{ fontFamily: 'var(--mono)', fontSize: 10.5, color: 'var(--ink-subtle)' }}>
                Decided by {item.reviewer || 'Reviewer'} · recorded in SHA-256 audit chain
              </div>
            )}
          </div>
        ))
      )}
    </div>
  );
}
