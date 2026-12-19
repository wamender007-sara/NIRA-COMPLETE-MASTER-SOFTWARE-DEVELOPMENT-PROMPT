import React, { useState } from 'react';
import { BarChart3, Download, Upload } from 'lucide-react';
import { apiDownload, apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';

interface EdaResponse {
  filename: string;
  cleaning_log: string[];
  eda: {
    rows: number;
    columns: number;
    column_names: string[];
    duplicate_rows: number;
    missing_counts: Record<string, number>;
    numeric_columns: string[];
    numeric_summary: Record<
      string,
      { count: number; mean: number; median: number; std: number; min: number; max: number; shapiro_normality_p: number | null }
    >;
    correlations: Array<{ var_a: string; var_b: string; pearson_r: number; p_value: number }>;
  };
  chart: { chart_type: string; image_base64: string } | null;
  ai_explanation: { explanation: string; provider_used: string } | null;
}

export function DataLabPage() {
  const { notify } = useAppStore();
  const [file, setFile] = useState<File | null>(null);
  const [chartType, setChartType] = useState('histogram');
  const [xCol, setXCol] = useState('');
  const [yCol, setYCol] = useState('');
  const [cleanOps, setCleanOps] = useState<string[]>(['drop_duplicates']);
  const [res, setRes] = useState<EdaResponse | null>(null);
  const [busy, setBusy] = useState(false);

  function toggleOp(op: string) {
    setCleanOps((prev) => (prev.includes(op) ? prev.filter((x) => x !== op) : [...prev, op]));
  }

  async function handleAnalyze(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('operations', cleanOps.join(','));
      fd.append('chart_type', chartType);
      fd.append('x_col', xCol);
      fd.append('y_col', yCol);
      fd.append('ask_ai', 'true');
      const data = await apiRequest<EdaResponse>('/datalab/analyze', { method: 'POST', body: fd });
      setRes(data);
      notify('success', `Analyzed ${data.eda.rows} rows x ${data.eda.columns} columns.`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Analysis failed');
    } finally {
      setBusy(false);
    }
  }

  async function handleExportPdf() {
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    fd.append('title', file.name.replace(/\.(csv|xlsx)$/i, ''));
    fd.append('chart_type', chartType);
    fd.append('x_col', xCol);
    fd.append('y_col', yCol);
    await apiDownload('/datalab/report-pdf', 'statistical_report.pdf', { method: 'POST', body: fd });
    notify('success', 'Statistical PDF report downloaded.');
  }

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2">
          <BarChart3 className="h-5 w-5 text-indigo-400" />
          Scientific Data Laboratory
        </h1>
        <p className="text-xs text-[var(--muted)]">
          Upload CSV/XLSX datasets for EDA, SciPy statistical tests, data cleaning, publication-DPI plots & PDF statistical reports.
        </p>
      </div>

      <form onSubmit={handleAnalyze} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3 text-xs">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-center">
          <label className="cursor-pointer flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2">
            <Upload className="h-4 w-4 text-indigo-400" />
            <span className="truncate">{file ? file.name : 'Upload CSV / XLSX...'}</span>
            <input type="file" accept=".csv,.xlsx,.tsv" className="hidden" onChange={(e) => setFile(e.target.files?.[0] || null)} />
          </label>

          <select
            value={chartType}
            onChange={(e) => setChartType(e.target.value)}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
          >
            <option value="histogram">Histogram</option>
            <option value="scatter">Scatter + Regression Fit</option>
            <option value="boxplot">Boxplot</option>
            <option value="heatmap">Correlation Heatmap</option>
            <option value="bar">Bar Chart</option>
            <option value="line">Line Series</option>
          </select>

          <input
            type="text"
            value={xCol}
            onChange={(e) => setXCol(e.target.value)}
            placeholder="X column (optional)"
            className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
          />
          <input
            type="text"
            value={yCol}
            onChange={(e) => setYCol(e.target.value)}
            placeholder="Y column (optional)"
            className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
          />
        </div>

        <div className="flex flex-wrap items-center gap-4">
          {[
            { id: 'drop_duplicates', label: 'Remove Duplicates' },
            { id: 'impute_mean', label: 'Impute Numeric Mean' },
            { id: 'drop_na', label: 'Drop Missing Rows' },
            { id: 'zscore_outlier_filter', label: 'Filter Outliers (|z| >= 3)' },
          ].map((op) => (
            <label key={op.id} className="flex items-center gap-1.5">
              <input type="checkbox" checked={cleanOps.includes(op.id)} onChange={() => toggleOp(op.id)} />
              <span>{op.label}</span>
            </label>
          ))}
        </div>

        <div className="flex gap-2">
          <button
            type="submit"
            disabled={!file || busy}
            className="rounded-lg bg-indigo-600 px-4 py-2 font-semibold text-white disabled:opacity-50"
          >
            {busy ? 'Computing...' : 'Run EDA & Plot'}
          </button>
          {res && (
            <button
              type="button"
              onClick={handleExportPdf}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-2"
            >
              <Download className="h-3.5 w-3.5" /> Export Statistical PDF
            </button>
          )}
        </div>
      </form>

      {res && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <div className="lg:col-span-6 space-y-4">
            <div tabIndex={0} role="region" aria-label="Numeric variable statistics" className="table-wrapper bg-[var(--surface)]">
              <table className="text-xs">
                <thead>
                  <tr className="text-left text-[var(--muted)]">
                    <th className="px-3 py-2">Variable</th>
                    <th className="px-3 py-2">Mean</th>
                    <th className="px-3 py-2">Median</th>
                    <th className="px-3 py-2">SD</th>
                    <th className="px-3 py-2">Shapiro p</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {Object.entries(res.eda.numeric_summary).map(([col, st]) => (
                    <tr key={col}>
                      <td className="px-3 py-2 font-semibold">{col}</td>
                      <td className="px-3 py-2">{st.mean}</td>
                      <td className="px-3 py-2">{st.median}</td>
                      <td className="px-3 py-2">{st.std}</td>
                      <td className="px-3 py-2">{st.shapiro_normality_p ?? 'n/a'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {res.ai_explanation && (
              <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 text-xs whitespace-pre-wrap leading-relaxed">
                <div className="font-semibold text-indigo-400 mb-1">
                  AI Data Interpretation ({res.ai_explanation.provider_used})
                </div>
                {res.ai_explanation.explanation}
              </div>
            )}
          </div>

          <div className="lg:col-span-6 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
            <div className="text-xs font-semibold mb-2">Scientific Chart ({res.chart?.chart_type})</div>
            {res.chart ? (
              <img
                src={`data:image/png;base64,${res.chart.image_base64}`}
                alt="Scientific statistical chart"
                className="w-full rounded-lg bg-white"
              />
            ) : (
              <p className="text-xs text-[var(--muted)]">Select numeric columns to render this chart type.</p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
