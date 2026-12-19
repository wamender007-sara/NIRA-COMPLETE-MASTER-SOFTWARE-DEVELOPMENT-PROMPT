import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { BookMarked, Search, Download, Upload, Copy, Trash2, AlertCircle } from 'lucide-react';
import { apiDownload, apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';

interface RefItem {
  id: string;
  cite_key: string;
  title: string;
  authors: string[];
  year: number | null;
  venue: string;
  doi: string;
  bibtex: string;
  verification_status: string;
  formatted: Record<'ieee' | 'apa7' | 'mla' | 'chicago' | 'harvard', string>;
}

export function CitationManagerPage() {
  const { activeProjectId, notify } = useAppStore();
  const [style, setStyle] = useState<'ieee' | 'apa7' | 'mla' | 'chicago' | 'harvard'>('apa7');
  const [doiInput, setDoiInput] = useState('');
  const [bibImport, setBibImport] = useState('');
  const [manualTitle, setManualTitle] = useState('');
  const [manualAuthors, setManualAuthors] = useState('');
  const [manualYear, setManualYear] = useState('2025');
  const [manualVenue, setManualVenue] = useState('');

  const { data, refetch } = useQuery({
    queryKey: ['citations', activeProjectId],
    queryFn: () =>
      apiRequest<{
        references: RefItem[];
        duplicates: Array<{ ref_a_id: string; ref_b_id: string; reason: string }>;
      }>(`/citations?project_id=${activeProjectId}`),
    enabled: Boolean(activeProjectId),
  });

  async function handleDoiLookup(e: React.FormEvent) {
    e.preventDefault();
    if (!doiInput.trim() || !activeProjectId) return;
    try {
      await apiRequest('/citations/doi-lookup', {
        method: 'POST',
        body: JSON.stringify({ doi: doiInput.trim(), project_id: activeProjectId, save: true }),
      });
      setDoiInput('');
      refetch();
      notify('success', 'Verified DOI metadata fetched from Crossref and saved.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'DOI lookup failed');
    }
  }

  async function handleManualAdd(e: React.FormEvent) {
    e.preventDefault();
    if (!manualTitle.trim() || !activeProjectId) return;
    const authors = manualAuthors.split(',').map((s) => s.trim()).filter(Boolean);
    const first = (authors[0]?.split(' ').pop() || 'ref').toLowerCase().replace(/[^a-z0-9]/g, '');
    await apiRequest('/citations', {
      method: 'POST',
      body: JSON.stringify({
        project_id: activeProjectId,
        cite_key: `${first}${manualYear}`,
        title: manualTitle.trim(),
        authors,
        year: Number(manualYear) || null,
        venue: manualVenue.trim(),
      }),
    });
    setManualTitle('');
    setManualAuthors('');
    setManualVenue('');
    refetch();
    notify('success', 'Reference added.');
  }

  async function handleBibImport() {
    if (!bibImport.trim() || !activeProjectId) return;
    try {
      const res = await apiRequest<{ imported_count: number }>('/citations/import-bibtex', {
        method: 'POST',
        body: JSON.stringify({ project_id: activeProjectId, bibtex: bibImport }),
      });
      setBibImport('');
      refetch();
      notify('success', `Imported ${res.imported_count} BibTeX entry/entries.`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'BibTeX import failed');
    }
  }

  async function handleDelete(id: string) {
    await apiRequest(`/citations/${id}`, { method: 'DELETE' });
    refetch();
  }

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <BookMarked className="h-5 w-5 text-indigo-400" />
            Citation Manager
          </h1>
          <p className="text-xs text-[var(--muted)]">
            IEEE, APA 7, MLA, Chicago & Harvard formatting, verified Crossref DOI lookup, BibTeX import/export & duplicate detection.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={style}
            onChange={(e) => setStyle(e.target.value as typeof style)}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs font-medium"
          >
            <option value="apa7">APA 7th</option>
            <option value="ieee">IEEE</option>
            <option value="mla">MLA 9th</option>
            <option value="chicago">Chicago</option>
            <option value="harvard">Harvard</option>
          </select>
          {activeProjectId && (
            <button
              type="button"
              onClick={() => apiDownload(`/citations/export-bibtex?project_id=${activeProjectId}`, 'references.bib')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs"
            >
              <Download className="h-3.5 w-3.5" /> Export .bib
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 text-xs">
        <form onSubmit={handleDoiLookup} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-2.5">
          <div className="font-semibold text-sm flex items-center gap-1.5">
            <Search className="h-4 w-4 text-indigo-400" />
            Verified Crossref DOI Lookup
          </div>
          <input
            type="text"
            value={doiInput}
            onChange={(e) => setDoiInput(e.target.value)}
            placeholder="e.g. 10.1038/nature14539"
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
          />
          <button type="submit" className="w-full rounded-lg bg-indigo-600 px-3 py-2 font-semibold text-white">
            Lookup & Add Verified Reference
          </button>
        </form>

        <form onSubmit={handleManualAdd} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-2">
          <div className="font-semibold text-sm">Manual Reference Entry</div>
          <input
            type="text"
            value={manualTitle}
            onChange={(e) => setManualTitle(e.target.value)}
            placeholder="Paper Title"
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5"
          />
          <input
            type="text"
            value={manualAuthors}
            onChange={(e) => setManualAuthors(e.target.value)}
            placeholder="Authors (comma-separated)"
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5"
          />
          <div className="grid grid-cols-2 gap-2">
            <input
              type="text"
              value={manualYear}
              onChange={(e) => setManualYear(e.target.value)}
              placeholder="Year"
              className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5"
            />
            <input
              type="text"
              value={manualVenue}
              onChange={(e) => setManualVenue(e.target.value)}
              placeholder="Journal / Venue"
              className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5"
            />
          </div>
          <button type="submit" className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5 font-medium hover:border-indigo-500">
            Save Reference
          </button>
        </form>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-2">
          <div className="font-semibold text-sm flex items-center gap-1.5">
            <Upload className="h-4 w-4 text-sky-400" />
            Import BibTeX
          </div>
          <textarea
            rows={4}
            value={bibImport}
            onChange={(e) => setBibImport(e.target.value)}
            placeholder="@article{key2025, author={...}, title={...}, year={2025}}"
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-2 font-mono text-[11px]"
          />
          <button type="button" onClick={handleBibImport} className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5 font-medium">
            Import BibTeX Entries
          </button>
        </div>
      </div>

      {(data?.duplicates || []).length > 0 && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200 flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>Detected {data?.duplicates.length} potential duplicate reference pair(s) in this project.</span>
        </div>
      )}

      <div className="space-y-2.5">
        {(data?.references || []).map((r) => (
          <div key={r.id} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 text-xs space-y-2">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="rounded bg-indigo-500/15 px-2 py-0.5 font-mono text-[11px] text-indigo-400">
                  @{r.cite_key}
                </span>
                <span className="rounded-full border border-[var(--border)] px-2 py-0.5 text-[10px] text-[var(--muted)]">
                  {r.verification_status}
                </span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => {
                    navigator.clipboard.writeText(r.formatted[style]);
                    notify('success', `Copied ${style.toUpperCase()} citation.`);
                  }}
                  className="inline-flex items-center gap-1 rounded border border-[var(--border)] px-2 py-1"
                >
                  <Copy className="h-3 w-3" /> Copy {style.toUpperCase()}
                </button>
                <button
                  type="button"
                  onClick={() => handleDelete(r.id)}
                  className="rounded p-1 text-red-400 hover:bg-[var(--surface-2)]"
                  title="Delete reference"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
            <div className="text-sm">{r.formatted[style]}</div>
          </div>
        ))}
        {(data?.references || []).length === 0 && (
          <div className="rounded-xl border border-dashed border-[var(--border)] p-8 text-center text-xs text-[var(--muted)]">
            No references in this project yet. Use Crossref DOI Lookup or Import BibTeX above.
          </div>
        )}
      </div>
    </div>
  );
}
