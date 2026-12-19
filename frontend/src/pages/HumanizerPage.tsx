import React, { useState } from 'react';
import { Wand2, Check, X, Copy, ShieldAlert } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';

interface DiffHunk {
  id: string;
  op: string;
  original: string;
  revised: string;
  changed: boolean;
  accepted: boolean;
}

interface HumanizeResult {
  mode: string;
  original_text: string;
  revised_text: string;
  preserved_tokens: string[];
  diff_hunks: DiffHunk[];
  provider_used: string;
  ethics_notice: string;
}

const MODES = [
  { id: 'academic', label: 'Academic' },
  { id: 'professional', label: 'Professional' },
  { id: 'technical', label: 'Technical' },
  { id: 'simple_english', label: 'Simple English' },
  { id: 'detailed', label: 'Detailed Explanation' },
  { id: 'concise', label: 'Concise' },
  { id: 'conversational', label: 'Conversational' },
];

export function HumanizerPage() {
  const { notify } = useAppStore();
  const [text, setText] = useState(
    'In order to validate $E = mc^2$, we utilize the the experimental protocol [1] due to the fact that baseline variance was high (Smith, 2024).'
  );
  const [mode, setMode] = useState('academic');
  const [res, setRes] = useState<HumanizeResult | null>(null);
  const [hunks, setHunks] = useState<DiffHunk[]>([]);
  const [loading, setLoading] = useState(false);

  async function handleHumanize(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const data = await apiRequest<HumanizeResult>('/ai/humanizer', {
        method: 'POST',
        body: JSON.stringify({ text, mode }),
      });
      setRes(data);
      setHunks(data.diff_hunks);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Humanizer failed');
    } finally {
      setLoading(false);
    }
  }

  function setHunkDecision(id: string, accepted: boolean) {
    setHunks((prev) => prev.map((h) => (h.id === id ? { ...h, accepted } : h)));
  }

  const finalAssembled = hunks.map((h) => (h.accepted ? h.revised : h.original)).filter(Boolean).join(' ');

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2">
          <Wand2 className="h-5 w-5 text-indigo-400" />
          AI Humanizer & Academic Flow Editor
        </h1>
        <p className="text-xs text-[var(--muted)]">
          Improve clarity, sentence flow, grammar, and tone while preserving citations, equations, and technical terminology.
        </p>
      </div>

      <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200 flex items-center gap-2">
        <ShieldAlert className="h-4 w-4 shrink-0" />
        <span>
          Responsible Writing Standard: Enhances naturalness, readability, and grammar. NIRA never promises AI-detector bypass.
        </span>
      </div>

      <form onSubmit={handleHumanize} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
        <div className="flex flex-wrap gap-1.5">
          {MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${
                mode === m.id
                  ? 'border-indigo-500 bg-indigo-600 text-white'
                  : 'border-[var(--border)] bg-[var(--surface-2)] text-[var(--muted)]'
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>

        <textarea
          rows={5}
          value={text}
          onChange={(e) => setText(e.target.value)}
          className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-3 text-sm outline-none focus:border-indigo-500"
        />

        <button
          type="submit"
          disabled={loading}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
        >
          {loading ? 'Refining...' : 'Analyze & Refine Writing'}
        </button>
      </form>

      {res && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold">Sentence-by-Sentence Review (Accept / Reject)</span>
              <span className="text-[var(--muted)]">Preserved: {res.preserved_tokens.join(', ') || 'None'}</span>
            </div>
            <div className="space-y-2.5">
              {hunks.map((h) => (
                <div key={h.id} className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)]/50 p-3 text-xs space-y-2">
                  <div className="text-red-300/80 line-through">{h.original}</div>
                  <div className="text-emerald-300 font-medium">{h.revised}</div>
                  {h.changed && (
                    <div className="flex items-center gap-2 pt-1">
                      <button
                        type="button"
                        onClick={() => setHunkDecision(h.id, true)}
                        className={`inline-flex items-center gap-1 rounded px-2 py-0.5 border ${
                          h.accepted ? 'border-emerald-500 bg-emerald-600/20 text-emerald-300' : 'border-[var(--border)]'
                        }`}
                      >
                        <Check className="h-3 w-3" /> Accept
                      </button>
                      <button
                        type="button"
                        onClick={() => setHunkDecision(h.id, false)}
                        className={`inline-flex items-center gap-1 rounded px-2 py-0.5 border ${
                          !h.accepted ? 'border-red-500 bg-red-600/20 text-red-300' : 'border-[var(--border)]'
                        }`}
                      >
                        <X className="h-3 w-3" /> Keep Original
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold">Final Accepted Output ({res.provider_used})</span>
              <button
                type="button"
                onClick={() => {
                  navigator.clipboard.writeText(finalAssembled);
                  notify('success', 'Copied revised text.');
                }}
                className="inline-flex items-center gap-1 rounded border border-[var(--border)] px-2.5 py-1"
              >
                <Copy className="h-3.5 w-3.5" /> Copy
              </button>
            </div>
            <div className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-4 text-sm leading-relaxed">
              {finalAssembled}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
