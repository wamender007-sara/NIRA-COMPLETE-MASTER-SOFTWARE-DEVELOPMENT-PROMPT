import React, { useState } from 'react';
import { ShieldCheck, Download, AlertTriangle } from 'lucide-react';
import { apiDownload, apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';

interface SimilarityResult {
  overall_similarity_pct: number;
  sentences_analyzed: number;
  sentence_matches: Array<{
    sentence_index: number;
    sentence: string;
    matched_source: string;
    source_scope: string;
    similarity: number;
    has_citation_marker: boolean;
  }>;
  missing_citation_warnings: Array<{
    sentence_index: number;
    sentence: string;
    source: string;
    similarity: number;
    warning: string;
  }>;
  coverage_disclosure: {
    internal_document_corpus: boolean;
    internal_sources_count: number;
    open_academic_index_checked: boolean;
    web_index_coverage: boolean;
    licensed_academic_databases: boolean;
    note: string;
  };
}

export function PlagiarismPage() {
  const { activeProjectId, notify } = useAppStore();
  const [title, setTitle] = useState('Manuscript Draft Check');
  const [text, setText] = useState('');
  const [referenceText, setReferenceText] = useState('');
  const [checkOpenIndex, setCheckOpenIndex] = useState(false);
  const [res, setRes] = useState<SimilarityResult | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleCheck(e: React.FormEvent) {
    e.preventDefault();
    if (text.trim().length < 20) {
      notify('error', 'Enter at least 20 characters to analyze.');
      return;
    }
    setLoading(true);
    try {
      const data = await apiRequest<SimilarityResult>('/plagiarism/check', {
        method: 'POST',
        body: JSON.stringify({
          project_id: activeProjectId || null,
          title,
          text,
          additional_corpus_texts: referenceText.trim()
            ? [{ id: 'manual', title: 'Comparison Reference Text', text: referenceText }]
            : [],
          check_open_academic_index: checkOpenIndex,
        }),
      });
      setRes(data);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Similarity check failed');
    } finally {
      setLoading(false);
    }
  }

  async function handleDownloadPdf() {
    await apiDownload('/plagiarism/report-pdf', `${title}_originality.pdf`, {
      method: 'POST',
      body: JSON.stringify({
        project_id: activeProjectId || null,
        title,
        text,
        additional_corpus_texts: referenceText.trim()
          ? [{ id: 'manual', title: 'Comparison Reference Text', text: referenceText }]
          : [],
        check_open_academic_index: checkOpenIndex,
      }),
    });
    notify('success', 'Originality PDF report downloaded.');
  }

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-indigo-400" />
          Plagiarism & Similarity Checker
        </h1>
        <p className="text-xs text-[var(--muted)]">
          Sentence & paragraph matching, missing citation alerts, explicit corpus scope disclosure & PDF originality reports.
        </p>
      </div>

      <form onSubmit={handleCheck} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3 text-xs">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Report Title"
            className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
          />
          <label className="flex items-center gap-2 px-2">
            <input
              type="checkbox"
              checked={checkOpenIndex}
              onChange={(e) => setCheckOpenIndex(e.target.checked)}
            />
            <span>Include OpenAlex Open Academic Abstract Index (online)</span>
          </label>
        </div>

        <textarea
          rows={6}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste your manuscript text to check against project documents and optional comparison text..."
          className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-3 text-sm"
        />

        <textarea
          rows={3}
          value={referenceText}
          onChange={(e) => setReferenceText(e.target.value)}
          placeholder="Optional: Paste a comparison source document text for direct internal matching..."
          className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-2.5"
        />

        <div className="flex gap-2">
          <button
            type="submit"
            disabled={loading}
            className="rounded-lg bg-indigo-600 px-4 py-2 font-semibold text-white"
          >
            {loading ? 'Scanning...' : 'Run Similarity Analysis'}
          </button>
          {res && (
            <button
              type="button"
              onClick={handleDownloadPdf}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-2"
            >
              <Download className="h-3.5 w-3.5" /> Download PDF Report
            </button>
          )}
        </div>
      </form>

      {res && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
              <div className="text-xs text-[var(--muted)]">Overall Sentence Overlap</div>
              <div className="mt-1 text-2xl font-bold">{res.overall_similarity_pct}%</div>
            </div>
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
              <div className="text-xs text-[var(--muted)]">Missing Citation Warnings</div>
              <div className="mt-1 text-2xl font-bold text-amber-400">{res.missing_citation_warnings.length}</div>
            </div>
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 text-xs">
              <div className="font-semibold mb-1">Coverage Scope</div>
              <p className="text-[var(--muted)]">{res.coverage_disclosure.note}</p>
            </div>
          </div>

          {res.missing_citation_warnings.length > 0 && (
            <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 space-y-2 text-xs">
              <div className="font-semibold text-amber-300 flex items-center gap-1.5">
                <AlertTriangle className="h-4 w-4" />
                Missing Citation Warnings
              </div>
              {res.missing_citation_warnings.map((w, i) => (
                <div key={i} className="border-t border-amber-500/20 pt-1.5">
                  Sentence #{w.sentence_index} ({Math.round(w.similarity * 100)}% match with {w.source}): "{w.sentence}"
                </div>
              ))}
            </div>
          )}

          {res.sentence_matches.length > 0 && (
            <div tabIndex={0} role="region" aria-label="Sentence similarity matches" className="table-wrapper bg-[var(--surface)]">
              <table className="text-xs">
                <thead>
                  <tr className="text-left text-[var(--muted)]">
                    <th className="px-4 py-2">Sentence #</th>
                    <th className="px-4 py-2">Similarity</th>
                    <th className="px-4 py-2">Source</th>
                    <th className="px-4 py-2">Cited</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {res.sentence_matches.map((m, idx) => (
                    <tr key={idx}>
                      <td className="px-4 py-2">{m.sentence_index}</td>
                      <td className="px-4 py-2">{Math.round(m.similarity * 100)}%</td>
                      <td className="px-4 py-2">{m.matched_source}</td>
                      <td className="px-4 py-2">{m.has_citation_marker ? 'Yes' : 'No (Warning)'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
