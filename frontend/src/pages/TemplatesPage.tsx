import React from 'react';
import { useNavigate } from 'react-router-dom';
import { LayoutTemplate, ArrowRight, FileEdit, Sigma, Table2, Presentation, GitBranch } from 'lucide-react';
import { apiRequest, base64ToBlob, triggerBlobDownload } from '../api/client';
import { useAppStore } from '../store/useAppStore';

export function TemplatesPage() {
  const navigate = useNavigate();
  const { activeProjectId, notify } = useAppStore();

  async function downloadWordTemplate(tpl: string, title: string) {
    const res = await apiRequest<{ docx_base64: string; filename: string }>('/studio/word/build', {
      method: 'POST',
      body: JSON.stringify({
        project_id: activeProjectId || null,
        title,
        html_content:
          '<h1>Abstract</h1><p>Summarize objectives, methodology, and findings.</p><h1>1. Introduction</h1><p>State research gap and contributions.</p><h1>2. Methodology</h1><p>Describe experimental setup and statistical validation.</p>',
        template: tpl,
        include_toc: true,
        save_to_project: Boolean(activeProjectId),
      }),
    });
    triggerBlobDownload(
      base64ToBlob(res.docx_base64, 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'),
      res.filename
    );
    notify('success', `Generated ${title}.docx`);
  }

  async function downloadExcelTemplate() {
    const res = await apiRequest<{ xlsx_base64: string; filename: string }>('/studio/excel/build', {
      method: 'POST',
      body: JSON.stringify({
        project_id: activeProjectId || null,
        title: 'Scientific_Experiment_Log',
        sheets: [
          {
            name: 'Trials',
            rows: [
              ['Trial_ID', 'Condition', 'Metric_A', 'Metric_B'],
              ['T01', 'Control', 0.72, 120],
              ['T02', 'Treatment_A', 0.85, 98],
              ['T03', 'Treatment_B', 0.91, 92],
              ['Mean', '', '=AVERAGE(C2:C4)', '=AVERAGE(D2:D4)'],
            ],
          },
        ],
        save_to_project: Boolean(activeProjectId),
      }),
    });
    triggerBlobDownload(
      base64ToBlob(res.xlsx_base64, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
      res.filename
    );
    notify('success', 'Downloaded Scientific Experiment Log workbook.');
  }

  const cards = [
    {
      title: 'IEEE Research Paper (LaTeX)',
      category: 'LaTeX Studio',
      desc: 'Two-column conference starter with amsmath, booktabs table, equation & BibTeX.',
      icon: Sigma,
      action: () => navigate('/latex'),
      actionLabel: 'Open in LaTeX Studio',
    },
    {
      title: 'APA 7th Edition Manuscript (DOCX)',
      category: 'Word Studio',
      desc: 'Centered title page, Times New Roman 12pt, automatic TOC & page numbers.',
      icon: FileEdit,
      action: () => downloadWordTemplate('apa', 'APA_7_Research_Manuscript'),
      actionLabel: 'Download DOCX Starter',
    },
    {
      title: 'Grant & Thesis Proposal (DOCX)',
      category: 'Word Studio',
      desc: 'Structured proposal with objectives, methodology, and references sections.',
      icon: FileEdit,
      action: () => downloadWordTemplate('proposal', 'Research_Proposal_Template'),
      actionLabel: 'Download DOCX Starter',
    },
    {
      title: 'Experimental Benchmark Sheet (XLSX)',
      category: 'Excel Studio',
      desc: 'Pre-configured experiment log with AVERAGE formulas & header styling.',
      icon: Table2,
      action: downloadExcelTemplate,
      actionLabel: 'Download XLSX Starter',
    },
    {
      title: 'Conference Research Deck (PPTX)',
      category: 'Presentation Studio',
      desc: '16:9 Academic Slate & IEEE Blue slide themes with speaker notes.',
      icon: Presentation,
      action: () => navigate('/presentation'),
      actionLabel: 'Open Presentation Studio',
    },
    {
      title: 'Research Methodology Pipeline',
      category: 'Diagram Generator',
      desc: 'Editable Mermaid research flow & system architecture templates.',
      icon: GitBranch,
      action: () => navigate('/diagrams'),
      actionLabel: 'Open Diagram Generator',
    },
  ];

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2">
          <LayoutTemplate className="h-5 w-5 text-indigo-400" />
          Research Templates Hub
        </h1>
        <p className="text-xs text-[var(--muted)]">
          Verified open-license academic starters across LaTeX, Word, Excel, PowerPoint & Diagrams.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.title} className="flex flex-col justify-between rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5 space-y-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="rounded-full border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-0.5 text-[11px] text-[var(--muted)]">
                    {c.category}
                  </span>
                  <Icon className="h-4 w-4 text-indigo-400" />
                </div>
                <h2 className="text-sm font-semibold">{c.title}</h2>
                <p className="text-xs text-[var(--muted)]">{c.desc}</p>
              </div>
              <button
                type="button"
                onClick={c.action}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-400 hover:underline"
              >
                <span>{c.actionLabel}</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
