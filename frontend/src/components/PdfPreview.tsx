import React, { useEffect, useRef, useState } from 'react';
import * as pdfjsLib from 'pdfjs-dist';
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import { ChevronLeft, ChevronRight, ZoomIn, ZoomOut } from 'lucide-react';

pdfjsLib.GlobalWorkerOptions.workerSrc = workerUrl;

interface PdfPreviewProps {
  pdfBase64?: string | null;
  pdfBytes?: Uint8Array | null;
  title?: string;
}

export function PdfPreview({ pdfBase64, pdfBytes, title = 'PDF Preview' }: PdfPreviewProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [numPages, setNumPages] = useState(0);
  const [pageNum, setPageNum] = useState(1);
  const [scale, setScale] = useState(1.15);
  const [error, setError] = useState('');
  const docRef = useRef<pdfjsLib.PDFDocumentProxy | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setError('');
      let bytes: Uint8Array | null = pdfBytes || null;
      if (!bytes && pdfBase64) {
        const bin = atob(pdfBase64);
        bytes = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      }
      if (!bytes) {
        setNumPages(0);
        return;
      }
      try {
        const loadingTask = pdfjsLib.getDocument({ data: bytes });
        const pdf = await loadingTask.promise;
        if (cancelled) return;
        docRef.current = pdf;
        setNumPages(pdf.numPages);
        setPageNum(1);
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Unable to render PDF.');
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [pdfBase64, pdfBytes]);

  useEffect(() => {
    let cancelled = false;
    async function renderPage() {
      const pdf = docRef.current;
      const canvas = canvasRef.current;
      if (!pdf || !canvas || pageNum < 1 || pageNum > pdf.numPages) return;
      const page = await pdf.getPage(pageNum);
      if (cancelled) return;
      const viewport = page.getViewport({ scale });
      canvas.width = viewport.width;
      canvas.height = viewport.height;
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      await page.render({ canvasContext: ctx, viewport }).promise;
    }
    renderPage();
    return () => {
      cancelled = true;
    };
  }, [numPages, pageNum, scale]);

  if (!pdfBase64 && !pdfBytes) {
    return (
      <div className="flex h-full min-h-[320px] items-center justify-center rounded-xl border border-dashed border-[var(--border)] bg-[var(--surface-2)]/40 text-sm text-[var(--muted)]">
        No PDF loaded yet. Compile LaTeX or upload/generate a PDF to preview with PDF.js.
      </div>
    );
  }

  return (
    <div className="flex flex-col rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/30">
      <div className="flex items-center justify-between border-b border-[var(--border)] px-3 py-2 text-xs">
        <span className="font-medium text-[var(--muted)]">{title}</span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setPageNum((p) => Math.max(1, p - 1))}
            disabled={pageNum <= 1}
            aria-label="Previous page"
            className="rounded border border-[var(--border)] p-1 disabled:opacity-40"
          >
            <ChevronLeft className="h-3.5 w-3.5" />
          </button>
          <span>
            {pageNum} / {numPages || 1}
          </span>
          <button
            type="button"
            onClick={() => setPageNum((p) => Math.min(numPages, p + 1))}
            disabled={pageNum >= numPages}
            aria-label="Next page"
            className="rounded border border-[var(--border)] p-1 disabled:opacity-40"
          >
            <ChevronRight className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setScale((s) => Math.max(0.6, +(s - 0.15).toFixed(2)))}
            aria-label="Zoom out"
            className="rounded border border-[var(--border)] p-1"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => setScale((s) => Math.min(2.2, +(s + 0.15).toFixed(2)))}
            aria-label="Zoom in"
            className="rounded border border-[var(--border)] p-1"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
      {error ? (
        <div className="p-4 text-sm text-red-400">{error}</div>
      ) : (
        <div className="max-h-[620px] overflow-auto p-4 flex justify-center">
          <canvas ref={canvasRef} className="rounded shadow-lg bg-white" />
        </div>
      )}
    </div>
  );
}
