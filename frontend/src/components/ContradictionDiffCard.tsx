import React from 'react';
import { AlertTriangle } from 'lucide-react';
import type { Contradiction } from '../types';

function highlightTerm(text: string, term: string, cls: string): React.ReactNode {
  if (!term) return text;
  const idx = text.toLowerCase().indexOf(term.toLowerCase());
  if (idx === -1) return text;
  return (
    <>
      {text.slice(0, idx)}
      <span className={cls}>{text.slice(idx, idx + term.length)}</span>
      {text.slice(idx + term.length)}
    </>
  );
}

export default function ContradictionDiffCard({ item }: { item: Contradiction }) {
  return (
    <div className="tc-diff" role="region" aria-label={`Policy contradiction on ${item.topic}`}>
      <div className="tc-diff-head">
        <AlertTriangle size={13} style={{ verticalAlign: '-2px', marginRight: 6 }} />
        {item.conflict_type === 'numeric_conflict' ? 'Numeric Threshold Conflict' : 'Obligation / Polarity Conflict'} ·{' '}
        {item.severity}
      </div>
      <div className="tc-diff-body">
        <div className="tc-clause-old">
          <div className="tc-doc-tag">
            <span>SUPERSEDED · {item.superseded_doc}</span>
            <span>Effective {item.superseded_date}</span>
          </div>
          <p>{highlightTerm(item.superseded_text, item.superseded_highlight, 'tc-mark-old')}</p>
        </div>
        <div className="tc-clause-new">
          <div className="tc-doc-tag">
            <span>CONTROLLING · {item.controlling_doc}</span>
            <span>Effective {item.controlling_date}</span>
          </div>
          <p>{highlightTerm(item.controlling_text, item.controlling_highlight, 'tc-mark-new')}</p>
        </div>
      </div>
    </div>
  );
}
