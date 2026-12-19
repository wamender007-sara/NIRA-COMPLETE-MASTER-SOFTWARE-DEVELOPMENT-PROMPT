import React, { useState } from 'react';
import { FileText, Download, Wand2, Scissors, Layers, Search } from 'lucide-react';
import { apiDownload, apiRequest, base64ToBlob, triggerBlobDownload } from '../api/client';
import { useAppStore } from '../store/useAppStore';
import { PdfPreview } from '../components/PdfPreview';

export function PdfStudioPage() {
  const { activeProjectId, notify } = useAppStore();
  const [tab, setTab] = useState<'create' | 'inspect' | 'transform' | 'merge'>('create');

  // Create Paper PDF state
  const [title, setTitle] = useState('Adaptive Neural Retrieval for Scientific Corpora');
  const [authors, setAuthors] = useState('Dr. Ada Lovelace, Alan Turing');
  const [abstract, setAbstract] = useState('We investigate deterministic provenance tracking across scientific PDFs and structured tables.');
  const [bodyText, setBodyText] = useState('Scientific publishing workflows rely on verifiable cross-references and lossless format conversions.');
  const [pdfBase64, setPdfBase64] = useState<string | null>(null);

  // Inspect / Extract state
  const [inspectFile, setInspectFile] = useState<File | null>(null);
  const [inspectRes, setInspectRes] = useState<{
    page_count: number;
    full_text: string;
    tables: Array<{ page_number: number; rows: unknown[][] }>;
    images: Array<{ page_number: number; width: number; height: number; ext: string }>;
  } | null>(null);

  // Transform / Convert state
  const [transformFile, setTransformFile] = useState<File | null>(null);
  const [operation, setOperation] = useState('compress');
  const [param, setParam] = useState('');
  const [ocrText, setOcrText] = useState('');

  // Merge state
  const [mergeFiles, setMergeFiles] = useState<FileList | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleCreatePdf(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiRequest<{ pdf_base64: string; filename: string }>('/studio/pdf/create', {
        method: 'POST',
        body: JSON.stringify({
          project_id: activeProjectId || null,
          title,
          authors: authors.split(',').map((s) => s.trim()).filter(Boolean),
          abstract,
          sections: [{ heading: '1. Introduction & Methodology', body: bodyText }],
          save_to_project: Boolean(activeProjectId),
        }),
      });
      setPdfBase64(res.pdf_base64);
      notify('success', 'Research PDF generated and previewed.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'PDF creation failed');
    } finally {
      setBusy(false);
    }
  }

  async function handleInspect() {
    if (!inspectFile) return;
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append('file', inspectFile);
      const res = await apiRequest<typeof inspectRes>('/studio/pdf/inspect', { method: 'POST', body: fd });
      setInspectRes(res);
      const buf = await inspectFile.arrayBuffer();
      const bytes = new Uint8Array(buf);
      let bin = '';
      for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
      setPdfBase64(btoa(bin));
      notify('success', `Extracted ${res?.page_count} page(s), ${res?.tables.length} table(s), ${res?.images.length} image(s).`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Inspection failed');
    } finally {
      setBusy(false);
    }
  }

  async function handleTransform(e: React.FormEvent) {
    e.preventDefault();
    if (!transformFile) return;
    setBusy(true);
    setOcrText('');
    try {
      const fd = new FormData();
      fd.append('file', transformFile);

      if (operation === 'to_docx' || operation === 'to_images') {
        const target = operation === 'to_docx' ? 'docx' : 'images';
        fd.append('target_format', target);
        await apiDownload(
          '/studio/pdf/convert',
          target === 'docx' ? 'converted.docx' : 'pdf_pages_png.zip',
          { method: 'POST', body: fd }
        );
      } else if (operation === 'ocr' || operation === 'text') {
        fd.append('target_format', operation);
        const res = await apiRequest<{ full_text?: string; text?: string; ocr_engine?: string }>('/studio/pdf/convert', {
          method: 'POST',
          body: fd,
        });
        setOcrText(res.full_text || res.text || '');
        if (res.ocr_engine) notify('info', `OCR Engine: ${res.ocr_engine}`);
      } else if (operation === 'split') {
        fd.append('ranges', param || '1');
        await apiDownload('/studio/pdf/split', 'split_pdfs.zip', { method: 'POST', body: fd });
      } else {
        fd.append('operation', operation);
        fd.append('param', param);
        await apiDownload('/studio/pdf/transform', `${operation}.pdf`, { method: 'POST', body: fd });
      }
      notify('success', `Completed PDF ${operation}.`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'PDF operation failed');
    } finally {
      setBusy(false);
    }
  }

  async function handleMerge(e: React.FormEvent) {
    e.preventDefault();
    if (!mergeFiles || mergeFiles.length < 2) {
      notify('error', 'Select at least 2 PDF files to merge.');
      return;
    }
    setBusy(true);
    try {
      const fd = new FormData();
      Array.from(mergeFiles).forEach((f) => fd.append('files', f));
      await apiDownload('/studio/pdf/merge', 'merged.pdf', { method: 'POST', body: fd });
      notify('success', 'Merged PDF downloaded.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Merge failed');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight flex items-center gap-2">
            <FileText className="h-5 w-5 text-indigo-400" />
            PDF Studio
          </h1>
          <p className="text-xs text-[var(--muted)]">
            Create, view (PDF.js), extract text/tables/images, merge, split, compress, rotate, watermark, annotate, OCR & convert.
          </p>
        </div>
        <div className="flex rounded-lg border border-[var(--border)] bg-[var(--surface)] p-1 text-xs">
          {[
            { id: 'create', label: 'Create PDF', icon: Wand2 },
            { id: 'inspect', label: 'Extract & View', icon: Search },
            { id: 'transform', label: 'Tools & Convert', icon: Scissors },
            { id: 'merge', label: 'Merge PDFs', icon: Layers },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id as typeof tab)}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium ${
                  tab === t.id ? 'bg-indigo-600 text-white' : 'text-[var(--muted)] hover:text-[var(--text)]'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-6 space-y-4">
          {tab === 'create' && (
            <form onSubmit={handleCreatePdf} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
              <label className="block space-y-1 text-xs">
                <span className="font-medium">Paper / Report Title</span>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs"
                />
              </label>
              <label className="block space-y-1 text-xs">
                <span className="font-medium">Authors (comma-separated)</span>
                <input
                  type="text"
                  value={authors}
                  onChange={(e) => setAuthors(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs"
                />
              </label>
              <label className="block space-y-1 text-xs">
                <span className="font-medium">Abstract</span>
                <textarea
                  rows={3}
                  value={abstract}
                  onChange={(e) => setAbstract(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-2.5 text-xs"
                />
              </label>
              <label className="block space-y-1 text-xs">
                <span className="font-medium">Body Sections</span>
                <textarea
                  rows={5}
                  value={bodyText}
                  onChange={(e) => setBodyText(e.target.value)}
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-2.5 text-xs"
                />
              </label>
              <div className="flex gap-2">
                <button
                  type="submit"
                  disabled={busy}
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
                >
                  {busy ? 'Building...' : 'Generate PDF'}
                </button>
                {pdfBase64 && (
                  <button
                    type="button"
                    onClick={() => triggerBlobDownload(base64ToBlob(pdfBase64, 'application/pdf'), `${title}.pdf`)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] px-3 py-2 text-xs"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download PDF
                  </button>
                )}
              </div>
            </form>
          )}

          {tab === 'inspect' && (
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
              <input
                type="file"
                accept=".pdf"
                onChange={(e) => setInspectFile(e.target.files?.[0] || null)}
                className="text-xs"
              />
              <button
                type="button"
                disabled={!inspectFile || busy}
                onClick={handleInspect}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
              >
                Extract Text, Tables & Images
              </button>
              {inspectRes && (
                <div className="space-y-3 pt-2 text-xs">
                  <div className="font-semibold">
                    Pages: {inspectRes.page_count} | Tables: {inspectRes.tables.length} | Images: {inspectRes.images.length}
                  </div>
                  <textarea
                    readOnly
                    rows={10}
                    value={inspectRes.full_text}
                    className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-2.5 font-mono text-[11px]"
                  />
                </div>
              )}
            </div>
          )}

          {tab === 'transform' && (
            <form onSubmit={handleTransform} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
              <input
                type="file"
                accept=".pdf"
                onChange={(e) => setTransformFile(e.target.files?.[0] || null)}
                className="text-xs"
              />
              <select
                value={operation}
                onChange={(e) => setOperation(e.target.value)}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs"
              >
                <option value="compress">Compress PDF</option>
                <option value="rotate">Rotate Pages (param: 90, 180, 270)</option>
                <option value="reorder">Reorder Pages (param: 2,1,3)</option>
                <option value="split">Split PDF (param: 1-2;3-4)</option>
                <option value="watermark">Add Watermark (param: watermark text)</option>
                <option value="headers_footers">Headers & Footers (param: Header | Footer)</option>
                <option value="to_docx">Convert PDF to DOCX</option>
                <option value="to_images">Convert PDF to PNG Images (ZIP)</option>
                <option value="ocr">Run OCR / Text Extraction</option>
              </select>
              <input
                type="text"
                value={param}
                onChange={(e) => setParam(e.target.value)}
                placeholder="Parameter (e.g. 90, 2,1, CONFIDENTIAL, Header | Footer)"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs"
              />
              <button
                type="submit"
                disabled={!transformFile || busy}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
              >
                Run Operation
              </button>
              {ocrText && (
                <textarea
                  readOnly
                  rows={8}
                  value={ocrText}
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-2.5 text-xs"
                />
              )}
            </form>
          )}

          {tab === 'merge' && (
            <form onSubmit={handleMerge} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
              <p className="text-xs text-[var(--muted)]">Select two or more PDFs to merge sequentially.</p>
              <input
                type="file"
                accept=".pdf"
                multiple
                onChange={(e) => setMergeFiles(e.target.files)}
                className="text-xs"
              />
              <button
                type="submit"
                disabled={busy}
                className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white"
              >
                Merge & Download PDF
              </button>
            </form>
          )}
        </div>

        <div className="lg:col-span-6">
          <PdfPreview pdfBase64={pdfBase64} title="PDF.js Live Document Viewer" />
        </div>
      </div>
    </div>
  );
}
