import React, { useState } from 'react';
import Editor from '@monaco-editor/react';
import { useQuery } from '@tanstack/react-query';
import { Sigma, Play, Download, Bug, Table } from 'lucide-react';
import { apiDownload, apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';
import { PdfPreview } from '../components/PdfPreview';

const MATH_SYMBOLS = [
  { label: 'α', snippet: '\\alpha' },
  { label: 'β', snippet: '\\beta' },
  { label: 'θ', snippet: '\\theta' },
  { label: 'λ', snippet: '\\lambda' },
  { label: 'Σ', snippet: '\\sum_{i=1}^{n}' },
  { label: '∫', snippet: '\\int_{a}^{b}' },
  { label: '∂', snippet: '\\frac{\\partial f}{\\partial x}' },
  { label: '√', snippet: '\\sqrt{x}' },
  { label: '≤', snippet: '\\leq' },
  { label: '≈', snippet: '\\approx' },
];

export function LatexStudioPage() {
  const { theme, notify } = useAppStore();
  const [title, setTitle] = useState('nira_manuscript');
  const [activeTab, setActiveTab] = useState<'tex' | 'bib'>('tex');
  const [texSource, setTexSource] = useState<string>(
    `\\documentclass[conference]{IEEEtran}\n\\usepackage{amsmath,booktabs}\n\n\\title{Modular Research Synthesis with NIRA}\n\\author{Research Author}\n\n\\begin{document}\n\\maketitle\n\n\\begin{abstract}\nWe present an integrated scientific authoring pipeline with verifiable references \\cite{nira2026}.\n\\end{abstract}\n\n\\section{Introduction}\nReproducible science connects data, equations, and prose cleanly.\n\n\\begin{equation}\nS(q, d) = \\frac{q \\cdot d}{\\|q\\| \\|d\\|}\n\\end{equation}\n\n\\end{document}`
  );
  const [bibSource, setBibSource] = useState<string>(
    `@article{nira2026,\n  author = {Researcher, A.},\n  title = {Modular Scientific Workspaces},\n  journal = {Journal of Research Systems},\n  year = {2026}\n}`
  );
  const [pdfBase64, setPdfBase64] = useState<string | null>(null);
  const [compileEngine, setCompileEngine] = useState('');
  const [diagnostics, setDiagnostics] = useState<Array<{ line: number; severity: string; message: string; fix: string }>>([]);
  const [compiling, setCompiling] = useState(false);

  const { data: templates } = useQuery({
    queryKey: ['latex-templates'],
    queryFn: () =>
      apiRequest<Record<string, { name: string; license: string; tex: string; bib: string }>>('/latex/templates'),
  });

  async function handleCompile() {
    setCompiling(true);
    try {
      const res = await apiRequest<{
        success: boolean;
        engine: string;
        log: string;
        diagnostics: typeof diagnostics;
        pdf_base64: string | null;
      }>('/latex/compile', {
        method: 'POST',
        body: JSON.stringify({ tex_source: texSource, bib_source: bibSource }),
      });
      setCompileEngine(res.engine);
      setDiagnostics(res.diagnostics || []);
      if (res.success && res.pdf_base64) {
        setPdfBase64(res.pdf_base64);
        notify('success', `Compiled PDF via ${res.engine}.`);
      } else {
        notify('error', `Compile failed (${res.engine}): ${res.log.slice(0, 120)}`);
      }
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Compile error');
    } finally {
      setCompiling(false);
    }
  }

  async function handleInsertTable() {
    const res = await apiRequest<{ latex: string }>('/latex/table', {
      method: 'POST',
      body: JSON.stringify({
        headers: ['Method', 'Accuracy', 'F1'],
        rows: [
          ['Baseline', '0.81', '0.79'],
          ['NIRA', '0.93', '0.92'],
        ],
        caption: 'Benchmark Comparison',
      }),
    });
    setTexSource((prev) => prev.replace('\\end{document}', `\n${res.latex}\n\n\\end{document}`));
    notify('info', 'Inserted booktabs LaTeX table.');
  }

  async function handleExportZip() {
    await apiDownload('/latex/export-zip', `${title}.zip`, {
      method: 'POST',
      body: JSON.stringify({ title, tex_source: texSource, bib_source: bibSource }),
    });
    notify('success', 'Exported LaTeX project ZIP (main.tex, references.bib, main.pdf).');
  }

  return (
    <div className="max-w-7xl mx-auto space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Sigma className="h-5 w-5 text-indigo-400" />
            LaTeX Scientific Studio (Monaco + Live Compiler)
          </h1>
          <p className="text-xs text-[var(--muted)]">
            Sandboxed TeX compilation, math symbols, BibTeX, static error debugger, academic templates & ZIP export.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="LaTeX Template"
            onChange={(e) => {
              const tpl = templates?.[e.target.value];
              if (tpl) {
                setTexSource(tpl.tex);
                if (tpl.bib) setBibSource(tpl.bib);
                notify('info', `Loaded template: ${tpl.name} (${tpl.license})`);
              }
            }}
            defaultValue=""
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs"
          >
            <option value="" disabled>
              Load Template...
            </option>
            {Object.entries(templates || {}).map(([k, tpl]) => (
              <option key={k} value={k}>
                {tpl.name}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={handleInsertTable}
            className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs"
          >
            <Table className="h-3.5 w-3.5" /> + Table
          </button>

          <button
            type="button"
            onClick={handleExportZip}
            className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs"
          >
            <Download className="h-3.5 w-3.5" /> Project ZIP
          </button>

          <button
            type="button"
            onClick={handleCompile}
            disabled={compiling}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500"
          >
            <Play className="h-3.5 w-3.5" />
            {compiling ? 'Compiling...' : 'Compile PDF'}
          </button>
        </div>
      </div>

      {/* Math Symbol Quick Palette */}
      <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs">
        <span className="text-[var(--muted)] mr-1">Symbols:</span>
        {MATH_SYMBOLS.map((sym) => (
          <button
            key={sym.label}
            type="button"
            onClick={() => setTexSource((prev) => prev + `\n$${sym.snippet}$`)}
            className="rounded border border-[var(--border)] bg-[var(--surface-2)] px-2 py-0.5 hover:border-indigo-500"
            title={sym.snippet}
          >
            {sym.label}
          </button>
        ))}
        {compileEngine && (
          <span className="ml-auto text-[11px] text-emerald-400">Engine: {compileEngine}</span>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-6 flex flex-col rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
          <div className="flex items-center justify-between border-b border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs">
            <div className="flex gap-1.5">
              <button
                type="button"
                onClick={() => setActiveTab('tex')}
                className={`rounded px-2.5 py-1 font-medium ${activeTab === 'tex' ? 'bg-indigo-600 text-white' : ''}`}
              >
                main.tex
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('bib')}
                className={`rounded px-2.5 py-1 font-medium ${activeTab === 'bib' ? 'bg-indigo-600 text-white' : ''}`}
              >
                references.bib
              </button>
            </div>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="rounded border border-[var(--border)] bg-[var(--surface)] px-2 py-0.5 text-[11px] w-36"
            />
          </div>

          <div className="h-[520px]">
            <Editor
              height="100%"
              language={activeTab === 'tex' ? 'latex' : 'bibtex'}
              theme={theme === 'light' ? 'light' : 'vs-dark'}
              value={activeTab === 'tex' ? texSource : bibSource}
              onChange={(val) => (activeTab === 'tex' ? setTexSource(val || '') : setBibSource(val || ''))}
              options={{ minimap: { enabled: false }, fontSize: 13, wordWrap: 'on' }}
            />
          </div>

          {diagnostics.length > 0 && (
            <div className="border-t border-[var(--border)] bg-[var(--surface-2)]/50 p-3 space-y-1.5 text-xs max-h-36 overflow-y-auto">
              <div className="font-semibold flex items-center gap-1.5 text-amber-400">
                <Bug className="h-3.5 w-3.5" />
                LaTeX Diagnostics ({diagnostics.length})
              </div>
              {diagnostics.map((d, idx) => (
                <div key={idx} className="text-[11px]">
                  <span className="font-mono text-red-400">Line {d.line}:</span> {d.message}{' '}
                  <span className="text-[var(--muted)]">({d.fix})</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="lg:col-span-6">
          <PdfPreview pdfBase64={pdfBase64} title="Compiled LaTeX PDF Preview" />
        </div>
      </div>
    </div>
  );
}
