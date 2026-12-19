import React, { useState } from 'react';
import { Table2, Download, Upload, Sparkles, Plus } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { apiRequest, base64ToBlob, triggerBlobDownload } from '../api/client';
import { useAppStore } from '../store/useAppStore';

export function ExcelStudioPage() {
  const { activeProjectId, notify } = useAppStore();
  const [title, setTitle] = useState('Experimental Benchmark Metrics');
  const [rows, setRows] = useState<(string | number)[][]>([
    ['Model', 'F1_Score', 'Latency_ms'],
    ['Baseline_TFIDF', 0.78, 14],
    ['BiLSTM_CRF', 0.84, 29],
    ['NIRA_Hybrid', 0.92, 31],
    ['Mean', '=AVERAGE(B2:B4)', '=AVERAGE(C2:C4)'],
  ]);
  const [evaluatedRows, setEvaluatedRows] = useState<(string | number)[][] | null>(null);
  const [formulaInput, setFormulaInput] = useState('=STDEV(B2:B4)');
  const [formulaExplanation, setFormulaExplanation] = useState('');

  function updateCell(r: number, c: number, val: string) {
    setRows((prev) => {
      const next = prev.map((row) => [...row]);
      const num = Number(val);
      next[r][c] = val !== '' && !val.startsWith('=') && !Number.isNaN(num) ? num : val;
      return next;
    });
  }

  async function handleBuildAndEvaluate(download: boolean) {
    try {
      const res = await apiRequest<{
        xlsx_base64: string;
        filename: string;
        sheets: Array<{ evaluated_rows: (string | number)[][] }>;
      }>('/studio/excel/build', {
        method: 'POST',
        body: JSON.stringify({
          project_id: activeProjectId || null,
          title,
          sheets: [{ name: 'Metrics', rows, style_header: true }],
          charts: [{ sheet: 'Metrics', kind: 'bar', title, min_col: 2, max_col: 2, max_row: Math.max(2, rows.length - 1) }],
          conditional_rules: [{ sheet: 'Metrics', range: `B2:B${rows.length}`, type: 'color_scale' }],
          save_to_project: Boolean(activeProjectId),
        }),
      });
      setEvaluatedRows(res.sheets[0]?.evaluated_rows || rows);
      if (download) {
        triggerBlobDownload(
          base64ToBlob(res.xlsx_base64, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
          res.filename
        );
      }
      notify('success', download ? 'XLSX exported with formulas & chart.' : 'Formulas evaluated.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Excel build failed');
    }
  }

  async function handleImport(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await apiRequest<{ sheets: Array<{ name: string; rows: (string | number)[][]; evaluated_rows: (string | number)[][] }> }>(
        '/studio/excel/parse',
        { method: 'POST', body: fd }
      );
      if (res.sheets[0]) {
        setRows(res.sheets[0].rows);
        setEvaluatedRows(res.sheets[0].evaluated_rows);
        setTitle(file.name.replace(/\.(xlsx|csv)$/i, ''));
      }
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Import failed');
    }
  }

  async function handleClean() {
    const res = await apiRequest<{ rows: (string | number)[][]; actions: string[] }>('/studio/excel/clean', {
      method: 'POST',
      body: JSON.stringify({ rows, operations: ['trim', 'deduplicate', 'fill_mean'] }),
    });
    setRows(res.rows);
    setEvaluatedRows(null);
    notify('info', res.actions.join('; ') || 'Data cleaned.');
  }

  async function handleExplainFormula() {
    const res = await apiRequest<{ explanation: string }>('/studio/excel/explain-formula', {
      method: 'POST',
      body: JSON.stringify({ formula: formulaInput }),
    });
    setFormulaExplanation(res.explanation);
  }

  const displayRows = evaluatedRows || rows;
  const chartData = displayRows.slice(1).map((r) => ({
    name: String(r[0] || ''),
    value: typeof r[1] === 'number' ? r[1] : Number(r[1]) || 0,
  }));

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Table2 className="h-5 w-5 text-indigo-400" />
            Excel Studio (openpyxl + Formulas + Charts)
          </h1>
          <p className="text-xs text-[var(--muted)]">
            Editable XLSX workbooks, live formula evaluation, data cleaning, conditional formatting & embedded Excel charts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="cursor-pointer inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs">
            <Upload className="h-3.5 w-3.5" />
            Import XLSX/CSV
            <input type="file" accept=".xlsx,.csv" className="hidden" onChange={handleImport} />
          </label>
          <button
            type="button"
            onClick={handleClean}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs"
          >
            Clean Data
          </button>
          <button
            type="button"
            onClick={() => handleBuildAndEvaluate(false)}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs"
          >
            Evaluate Formulas
          </button>
          <button
            type="button"
            onClick={() => handleBuildAndEvaluate(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white"
          >
            <Download className="h-3.5 w-3.5" />
            Export XLSX
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-8 space-y-3">
          <div className="flex items-center gap-3">
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-sm font-semibold"
            />
            <button
              type="button"
              onClick={() => setRows((r) => [...r, Array(r[0]?.length || 3).fill('')])}
              className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs"
            >
              <Plus className="h-3.5 w-3.5" /> Row
            </button>
          </div>

          <div tabIndex={0} role="region" aria-label="Spreadsheet grid" className="table-wrapper bg-[var(--surface)]">
            <table className="text-xs">
              <tbody>
                {rows.map((row, rIdx) => (
                  <tr key={rIdx} className={rIdx === 0 ? 'bg-[var(--surface-2)] font-semibold' : ''}>
                    <td className="border-b border-r border-[var(--border)] px-2 py-1.5 text-[10px] text-[var(--muted)] w-8 text-center">
                      {rIdx + 1}
                    </td>
                    {row.map((cell, cIdx) => (
                      <td key={cIdx} className="border-b border-r border-[var(--border)] p-0">
                        <input
                          type="text"
                          value={String(cell ?? '')}
                          onChange={(e) => updateCell(rIdx, cIdx, e.target.value)}
                          className="w-full bg-transparent px-2.5 py-1.5 outline-none focus:bg-indigo-500/10"
                        />
                        {evaluatedRows && typeof cell === 'string' && cell.startsWith('=') && (
                          <div className="px-2.5 pb-1 text-[10px] text-emerald-400">
                            = {String(evaluatedRows[rIdx]?.[cIdx] ?? '')}
                          </div>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="lg:col-span-4 space-y-4">
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-2">
            <div className="text-xs font-semibold flex items-center gap-1.5">
              <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
              Formula Assistant & Explainer
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={formulaInput}
                onChange={(e) => setFormulaInput(e.target.value)}
                className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-1.5 font-mono text-xs"
              />
              <button
                type="button"
                onClick={handleExplainFormula}
                className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white"
              >
                Explain
              </button>
            </div>
            {formulaExplanation && <p className="text-xs text-[var(--muted)]">{formulaExplanation}</p>}
          </div>

          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-2">
            <div className="text-xs font-semibold">Live Chart Preview (Column B)</div>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="value" fill="#6366f1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
