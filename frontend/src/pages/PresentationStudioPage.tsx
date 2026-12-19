import React, { useState } from 'react';
import { Presentation, Plus, ArrowUp, ArrowDown, Trash2, Download, Sparkles } from 'lucide-react';
import { apiDownload, apiRequest, base64ToBlob, triggerBlobDownload } from '../api/client';
import { useAppStore } from '../store/useAppStore';

interface SlideItem {
  title: string;
  bullets: string[];
  notes: string;
}

export function PresentationStudioPage() {
  const { activeProjectId, notify } = useAppStore();
  const [title, setTitle] = useState('NIRA Research Symposium Deck');
  const [subtitle, setSubtitle] = useState('Automated Scientific Productivity & Verification');
  const [theme, setTheme] = useState('academic_slate');
  const [paperText, setPaperText] = useState('');
  const [slides, setSlides] = useState<SlideItem[]>([
    {
      title: 'Problem Statement & Research Gap',
      bullets: ['Fragmented tooling across LaTeX, PDF, spreadsheets & citations', 'High risk of unverified claims in manual synthesis'],
      notes: 'Introduce the core motivation behind unified scholarly workspaces.',
    },
    {
      title: 'Proposed NIRA Architecture',
      bullets: ['Dual Local & Cloud deployment from a single codebase', 'Source-grounded retrieval with exact page citations'],
      notes: 'Walk through the modular backend services and security boundaries.',
    },
  ]);

  function moveSlide(idx: number, dir: -1 | 1) {
    const target = idx + dir;
    if (target < 0 || target >= slides.length) return;
    const next = [...slides];
    [next[idx], next[target]] = [next[target], next[idx]];
    setSlides(next);
  }

  async function handleGenerateFromPaper() {
    if (paperText.trim().length < 20) {
      notify('error', 'Paste at least 20 characters of paper text.');
      return;
    }
    const res = await apiRequest<{ slides: SlideItem[] }>('/studio/pptx/paper-to-slides', {
      method: 'POST',
      body: JSON.stringify({ title, paper_text: paperText, max_slides: 8 }),
    });
    setSlides(res.slides);
    notify('success', `Generated ${res.slides.length} slides from paper.`);
  }

  async function handleExportPptx() {
    const res = await apiRequest<{ pptx_base64: string; filename: string }>('/studio/pptx/build', {
      method: 'POST',
      body: JSON.stringify({
        project_id: activeProjectId || null,
        title,
        subtitle,
        theme,
        slides,
        save_to_project: Boolean(activeProjectId),
      }),
    });
    triggerBlobDownload(
      base64ToBlob(res.pptx_base64, 'application/vnd.openxmlformats-officedocument.presentationml.presentation'),
      res.filename
    );
    notify('success', 'Editable PPTX downloaded.');
  }

  async function handleExportPdf() {
    await apiDownload('/studio/pptx/to-pdf', `${title}.pdf`, {
      method: 'POST',
      body: JSON.stringify({ title, subtitle, theme, slides, save_to_project: false }),
    });
    notify('success', 'Presentation PDF exported.');
  }

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Presentation className="h-5 w-5 text-indigo-400" />
            Presentation Studio (python-pptx + PDF Export)
          </h1>
          <p className="text-xs text-[var(--muted)]">
            Convert research papers to conference decks, edit slides, reorder, attach speaker notes & export PPTX or PDF.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={theme}
            onChange={(e) => setTheme(e.target.value)}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs"
          >
            <option value="academic_slate">Academic Slate</option>
            <option value="minimal_ivory">Minimal Ivory</option>
            <option value="ieee_blue">IEEE Conference Blue</option>
            <option value="midnight_lab">Midnight Lab Emerald</option>
          </select>
          <button
            type="button"
            onClick={handleExportPdf}
            className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs"
          >
            Export PDF
          </button>
          <button
            type="button"
            onClick={handleExportPptx}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white"
          >
            <Download className="h-3.5 w-3.5" />
            Download PPTX
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-4 space-y-4">
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3 text-xs">
            <div className="font-semibold text-sm">Deck Metadata</div>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Presentation Title"
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
            />
            <input
              type="text"
              value={subtitle}
              onChange={(e) => setSubtitle(e.target.value)}
              placeholder="Subtitle / Venue"
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
            />
          </div>

          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3 text-xs">
            <div className="font-semibold text-sm flex items-center gap-1.5">
              <Sparkles className="h-4 w-4 text-indigo-400" />
              Research Paper → Slides
            </div>
            <textarea
              rows={6}
              value={paperText}
              onChange={(e) => setPaperText(e.target.value)}
              placeholder="Paste Abstract, Methodology, Results, Conclusion..."
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-2.5"
            />
            <button
              type="button"
              onClick={handleGenerateFromPaper}
              className="w-full rounded-lg bg-indigo-600 px-3 py-2 font-semibold text-white"
            >
              Generate Slide Outline
            </button>
          </div>
        </div>

        <div className="lg:col-span-8 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold">Slides ({slides.length})</span>
            <button
              type="button"
              onClick={() =>
                setSlides((s) => [...s, { title: `Slide ${s.length + 1}`, bullets: ['Key takeaway'], notes: '' }])
              }
              className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs"
            >
              <Plus className="h-3.5 w-3.5" /> Add Slide
            </button>
          </div>

          {slides.map((sl, idx) => (
            <div key={idx} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <input
                  type="text"
                  value={sl.title}
                  onChange={(e) =>
                    setSlides((prev) => prev.map((x, i) => (i === idx ? { ...x, title: e.target.value } : x)))
                  }
                  className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5 text-sm font-semibold"
                />
                <div className="flex items-center gap-1">
                  <button type="button" onClick={() => moveSlide(idx, -1)} className="rounded p-1 hover:bg-[var(--surface-2)]" title="Move up">
                    <ArrowUp className="h-3.5 w-3.5" />
                  </button>
                  <button type="button" onClick={() => moveSlide(idx, 1)} className="rounded p-1 hover:bg-[var(--surface-2)]" title="Move down">
                    <ArrowDown className="h-3.5 w-3.5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => setSlides((prev) => prev.filter((_, i) => i !== idx))}
                    className="rounded p-1 text-red-400 hover:bg-[var(--surface-2)]"
                    title="Delete slide"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
              <textarea
                rows={3}
                value={sl.bullets.join('\n')}
                onChange={(e) =>
                  setSlides((prev) =>
                    prev.map((x, i) => (i === idx ? { ...x, bullets: e.target.value.split('\n') } : x))
                  )
                }
                placeholder="One bullet per line..."
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-2.5 text-xs"
              />
              <input
                type="text"
                value={sl.notes}
                onChange={(e) =>
                  setSlides((prev) => prev.map((x, i) => (i === idx ? { ...x, notes: e.target.value } : x)))
                }
                placeholder="Speaker notes..."
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5 text-xs text-[var(--muted)]"
              />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
