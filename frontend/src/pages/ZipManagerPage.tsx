import React, { useState } from 'react';
import { FileArchive, ShieldCheck, Download, Upload } from 'lucide-react';
import { apiDownload, apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';

interface ZipInspectResult {
  valid: boolean;
  entry_count: number;
  total_uncompressed_bytes: number;
  files: Array<{ path: string; size_bytes: number; preview: string | null }>;
}

export function ZipManagerPage() {
  const { activeProjectId, notify } = useAppStore();
  const [inspectRes, setInspectRes] = useState<ZipInspectResult | null>(null);
  const [selectedPreview, setSelectedPreview] = useState<string | null>(null);
  const [bundleFiles, setBundleFiles] = useState<FileList | null>(null);
  const [archiveName, setArchiveName] = useState('research_bundle.zip');

  async function handleInspectZip(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await apiRequest<ZipInspectResult>('/studio/zip/inspect', { method: 'POST', body: fd });
      setInspectRes(res);
      setSelectedPreview(res.files[0]?.preview ?? null);
      notify('success', `Validated ${res.entry_count} safe entries.`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'ZIP validation failed');
    }
  }

  async function handleCreateZip(e: React.FormEvent) {
    e.preventDefault();
    if (!bundleFiles || bundleFiles.length === 0) return;
    const fd = new FormData();
    fd.append('archive_name', archiveName);
    Array.from(bundleFiles).forEach((f) => fd.append('files', f));
    try {
      await apiDownload('/studio/zip/create', archiveName, { method: 'POST', body: fd });
      notify('success', 'ZIP archive created and downloaded.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create ZIP');
    }
  }

  async function handlePackageProject(packageType: 'full' | 'latex' | 'assets') {
    if (!activeProjectId) {
      notify('error', 'Select an active project first.');
      return;
    }
    try {
      await apiDownload('/studio/zip/package-project', `project_${packageType}.zip`, {
        method: 'POST',
        body: JSON.stringify({ project_id: activeProjectId, package_type: packageType }),
      });
      notify('success', `Downloaded ${packageType} project archive.`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Project packaging failed');
    }
  }

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2">
          <FileArchive className="h-5 w-5 text-indigo-400" />
          ZIP Project Manager
        </h1>
        <p className="text-xs text-[var(--muted)]">
          Safe archive extraction & validation (ZIP bomb & path-traversal protection), nested file preview, and research packaging.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Inspect Archive */}
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3 text-xs">
          <div className="font-semibold text-sm flex items-center gap-1.5">
            <ShieldCheck className="h-4 w-4 text-emerald-400" />
            Validate & Extract ZIP
          </div>
          <label className="block cursor-pointer rounded-lg border border-dashed border-[var(--border)] p-4 text-center hover:border-indigo-500">
            <Upload className="mx-auto h-5 w-5 text-indigo-400 mb-1" />
            <span>Select .zip archive to inspect</span>
            <input type="file" accept=".zip" className="hidden" onChange={handleInspectZip} />
          </label>
          {inspectRes && (
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-2.5 text-emerald-300">
              Archive Verified Safe • {inspectRes.entry_count} entries • {inspectRes.total_uncompressed_bytes} bytes
            </div>
          )}
        </div>

        {/* Create Custom ZIP */}
        <form onSubmit={handleCreateZip} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3 text-xs">
          <div className="font-semibold text-sm">Create ZIP Archive</div>
          <input
            type="text"
            value={archiveName}
            onChange={(e) => setArchiveName(e.target.value)}
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
          />
          <input type="file" multiple onChange={(e) => setBundleFiles(e.target.files)} />
          <button
            type="submit"
            disabled={!bundleFiles}
            className="w-full rounded-lg bg-indigo-600 px-3 py-2 font-semibold text-white disabled:opacity-50"
          >
            Package & Download ZIP
          </button>
        </form>

        {/* Project Packaging Presets */}
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-2.5 text-xs">
          <div className="font-semibold text-sm">Package Active Project</div>
          <button
            type="button"
            onClick={() => handlePackageProject('full')}
            className="w-full flex items-center justify-between rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 hover:border-indigo-500"
          >
            <span>Complete Research Deliverable</span>
            <Download className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => handlePackageProject('latex')}
            className="w-full flex items-center justify-between rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 hover:border-indigo-500"
          >
            <span>LaTeX Source Bundle (.tex/.bib)</span>
            <Download className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => handlePackageProject('assets')}
            className="w-full flex items-center justify-between rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 hover:border-indigo-500"
          >
            <span>Figures, Spreadsheets & Datasets</span>
            <Download className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {inspectRes && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-1.5 max-h-96 overflow-y-auto text-xs">
            <div className="font-semibold mb-2">Extracted Files</div>
            {inspectRes.files.map((f) => (
              <button
                key={f.path}
                type="button"
                onClick={() => setSelectedPreview(f.preview)}
                className="w-full flex items-center justify-between rounded-lg border border-[var(--border)] px-3 py-1.5 text-left hover:bg-[var(--surface-2)]"
              >
                <span className="truncate font-mono">{f.path}</span>
                <span className="text-[var(--muted)]">{f.size_bytes} B</span>
              </button>
            ))}
          </div>
          <div className="lg:col-span-7 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
            <div className="text-xs font-semibold mb-2">File Content Preview</div>
            <pre className="max-h-80 overflow-auto rounded-lg bg-[var(--surface-2)] p-3 text-[11px] font-mono">
              {selectedPreview || 'Select a text/code/LaTeX/CSV entry to preview.'}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
