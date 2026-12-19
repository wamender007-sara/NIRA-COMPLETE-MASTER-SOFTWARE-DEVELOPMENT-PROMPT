import React, { useState } from 'react';
import { useEditor, EditorContent } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Underline from '@tiptap/extension-underline';
import Table from '@tiptap/extension-table';
import TableRow from '@tiptap/extension-table-row';
import TableCell from '@tiptap/extension-table-cell';
import TableHeader from '@tiptap/extension-table-header';
import Placeholder from '@tiptap/extension-placeholder';
import { FileEdit, Download, Upload, SpellCheck, Bold, Italic, Underline as ULine, List, ListOrdered, Heading1, Heading2 } from 'lucide-react';
import { apiRequest, base64ToBlob, triggerBlobDownload } from '../api/client';
import { useAppStore } from '../store/useAppStore';

export function WordStudioPage() {
  const { activeProjectId, notify } = useAppStore();
  const [title, setTitle] = useState('Research Manuscript Draft');
  const [template, setTemplate] = useState('academic');
  const [headerText, setHeaderText] = useState('NIRA Academic Series');
  const [footerText, setFooterText] = useState('Confidential Draft');
  const [includeToc, setIncludeToc] = useState(true);
  const [includePageNumbers, setIncludePageNumbers] = useState(true);
  const [grammarIssues, setGrammarIssues] = useState<Array<{ type: string; excerpt: string; suggestion: string }>>([]);
  const [busy, setBusy] = useState(false);

  const editor = useEditor({
    extensions: [
      StarterKit,
      Underline,
      Table.configure({ resizable: true }),
      TableRow,
      TableHeader,
      TableCell,
      Placeholder.configure({ placeholder: 'Write your manuscript, methodology, or report...' }),
    ],
    content:
      '<h1>1. Introduction</h1><p>This manuscript investigates reproducible scientific workflows using structured authoring.</p><h2>2. Experimental Protocol</h2><ul><li>Controlled baseline comparison</li><li>Automated statistical validation</li></ul>',
  });

  async function handleExportDocx() {
    if (!editor) return;
    setBusy(true);
    try {
      const res = await apiRequest<{ docx_base64: string; filename: string }>('/studio/word/build', {
        method: 'POST',
        body: JSON.stringify({
          project_id: activeProjectId || null,
          title,
          html_content: editor.getHTML(),
          template,
          header_text: headerText,
          footer_text: footerText,
          include_toc: includeToc,
          include_page_numbers: includePageNumbers,
          save_to_project: Boolean(activeProjectId),
        }),
      });
      triggerBlobDownload(
        base64ToBlob(res.docx_base64, 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'),
        res.filename
      );
      notify('success', 'DOCX exported and saved to project.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'DOCX export failed');
    } finally {
      setBusy(false);
    }
  }

  async function handleImportDocx(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !editor) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      const parsed = await apiRequest<{ html: string }>('/studio/word/parse', { method: 'POST', body: fd });
      editor.commands.setContent(parsed.html);
      setTitle(file.name.replace(/\.docx$/i, ''));
      notify('success', `Imported ${file.name}`);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'DOCX import failed');
    }
  }

  async function handleGrammarCheck() {
    if (!editor) return;
    const res = await apiRequest<{ issues: typeof grammarIssues }>('/studio/word/grammar-check', {
      method: 'POST',
      body: JSON.stringify({ text: editor.getText() }),
    });
    setGrammarIssues(res.issues);
    notify('info', `Found ${res.issues.length} grammar/style suggestion(s).`);
  }

  return (
    <div className="max-w-7xl mx-auto space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <FileEdit className="h-5 w-5 text-indigo-400" />
            Word Studio (TipTap + python-docx)
          </h1>
          <p className="text-xs text-[var(--muted)]">
            Rich-text editing, academic templates, automatic TOC, headers/footers, page numbers, grammar analysis & DOCX export.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="cursor-pointer inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs font-medium">
            <Upload className="h-3.5 w-3.5" />
            Import DOCX
            <input type="file" accept=".docx" className="hidden" onChange={handleImportDocx} />
          </label>
          <button
            type="button"
            onClick={handleGrammarCheck}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-1.5 text-xs font-medium"
          >
            <SpellCheck className="h-3.5 w-3.5 text-emerald-400" />
            Grammar Check
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={handleExportDocx}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500"
          >
            <Download className="h-3.5 w-3.5" />
            Export DOCX
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-9 rounded-xl border border-[var(--border)] bg-[var(--surface)] overflow-hidden">
          {/* Formatting Toolbar */}
          <div className="flex flex-wrap items-center gap-1.5 border-b border-[var(--border)] bg-[var(--surface-2)] px-3 py-2">
            <button type="button" onClick={() => editor?.chain().focus().toggleHeading({ level: 1 }).run()} className="rounded p-1.5 hover:bg-[var(--surface)]" title="Heading 1">
              <Heading1 className="h-4 w-4" />
            </button>
            <button type="button" onClick={() => editor?.chain().focus().toggleHeading({ level: 2 }).run()} className="rounded p-1.5 hover:bg-[var(--surface)]" title="Heading 2">
              <Heading2 className="h-4 w-4" />
            </button>
            <button type="button" onClick={() => editor?.chain().focus().toggleBold().run()} className="rounded p-1.5 hover:bg-[var(--surface)]" title="Bold">
              <Bold className="h-4 w-4" />
            </button>
            <button type="button" onClick={() => editor?.chain().focus().toggleItalic().run()} className="rounded p-1.5 hover:bg-[var(--surface)]" title="Italic">
              <Italic className="h-4 w-4" />
            </button>
            <button type="button" onClick={() => editor?.chain().focus().toggleUnderline().run()} className="rounded p-1.5 hover:bg-[var(--surface)]" title="Underline">
              <ULine className="h-4 w-4" />
            </button>
            <button type="button" onClick={() => editor?.chain().focus().toggleBulletList().run()} className="rounded p-1.5 hover:bg-[var(--surface)]" title="Bullet List">
              <List className="h-4 w-4" />
            </button>
            <button type="button" onClick={() => editor?.chain().focus().toggleOrderedList().run()} className="rounded p-1.5 hover:bg-[var(--surface)]" title="Numbered List">
              <ListOrdered className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={() => editor?.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run()}
              className="rounded border border-[var(--border)] px-2 py-1 text-[11px] hover:bg-[var(--surface)]"
            >
              + Table
            </button>
          </div>

          <div className="p-6">
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mb-4 w-full border-b border-[var(--border)] bg-transparent pb-2 text-2xl font-bold outline-none"
            />
            <EditorContent editor={editor} />
          </div>
        </div>

        {/* Document Settings & Grammar Panel */}
        <div className="lg:col-span-3 space-y-4">
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3 text-xs">
            <div className="font-semibold text-sm">Document Layout</div>
            <label className="block space-y-1">
              <span>Academic Template</span>
              <select
                value={template}
                onChange={(e) => setTemplate(e.target.value)}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-1.5"
              >
                <option value="academic">Standard Academic</option>
                <option value="ieee">IEEE Manuscript</option>
                <option value="apa">APA 7th Edition</option>
                <option value="proposal">Research Proposal</option>
                <option value="lab_report">Laboratory Report</option>
              </select>
            </label>
            <label className="block space-y-1">
              <span>Header Text</span>
              <input
                type="text"
                value={headerText}
                onChange={(e) => setHeaderText(e.target.value)}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-1.5"
              />
            </label>
            <label className="block space-y-1">
              <span>Footer Text</span>
              <input
                type="text"
                value={footerText}
                onChange={(e) => setFooterText(e.target.value)}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-1.5"
              />
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={includeToc} onChange={(e) => setIncludeToc(e.target.checked)} />
              <span>Include Table of Contents</span>
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={includePageNumbers} onChange={(e) => setIncludePageNumbers(e.target.checked)} />
              <span>Include Page Numbers</span>
            </label>
          </div>

          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-2 text-xs">
            <div className="font-semibold text-sm">Style & Grammar Diagnostics</div>
            {grammarIssues.length === 0 ? (
              <p className="text-[var(--muted)]">Run Grammar Check to inspect repetition, wordiness, and sentence readability.</p>
            ) : (
              grammarIssues.map((iss, i) => (
                <div key={i} className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)]/50 p-2.5">
                  <div className="font-semibold uppercase text-[10px] text-amber-400">{iss.type}</div>
                  <div className="italic text-[11px]">"{iss.excerpt}"</div>
                  <div className="mt-1 text-[var(--muted)]">{iss.suggestion}</div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
