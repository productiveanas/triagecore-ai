import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import App from './App';

describe('TriageCore AI Workbench', () => {
  it('renders archival header, sample queries, and verify action', () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ approvals: [], valid: true, checked: 0, available: false }),
      })
    );
    render(<App />);
    expect(screen.getByText(/Archival Compliance & Contradiction Workbench/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Verify Policy/i })).toBeInTheDocument();
    expect(screen.getByText(/SLA breach notification deadline/i)).toBeInTheDocument();
    vi.unstubAllGlobals();
  });
});
