import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Sparkles, Send, BookOpen, AlertCircle } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';

interface DocItem {
  id: string;
  title: string;
  doc_type: string;
}

interface CitationHit {
  doc_id: string;
  title: string;
  page_number: number;
  excerpt: string;
  score: number;
}

interface ResearchResponse {
  task: string;
  answer: string;
  citations: CitationHit[];
  provider_used: string;
  model: string;
  estimated_tokens: number;
}

export function AiAssistantPage() {
  const { activeProjectId, notify } = useAppStore();
  const [task, setTask] = useState('topic_exploration');
  const [prompt, setPrompt] = useState('');
  const [extraContext, setExtraContext] = useState('');
  const [selectedDocs, setSelectedDocs] = useState<string[]>([]);
  const [provider, setProvider] = useState('auto');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ResearchResponse | null>(null);

  const { data: tasks } = useQuery({
    queryKey: ['ai-tasks'],
    queryFn: () => apiRequest<Record<string, string>>('/ai/research/tasks'),
  });

  const { data: docs } = useQuery({
    queryKey: ['project-docs', activeProjectId],
    queryFn: () => apiRequest<DocItem[]>(`/documents?project_id=${activeProjectId}`),
    enabled: Boolean(activeProjectId),
  });

  function toggleDoc(id: string) {
    setSelectedDocs((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  async function handleRun(e: React.FormEvent) {
    e.preventDefault();
    if (!prompt.trim()) return;
    setLoading(true);
    try {
      const res = await apiRequest<ResearchResponse>('/ai/research', {
        method: 'POST',
        body: JSON.stringify({
          project_id: activeProjectId || null,
          task,
          prompt,
          document_ids: selectedDocs,
          extra_context: extraContext,
          preferred_provider: provider === 'auto' ? null : provider,
        }),
      });
      setResult(res);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Research request failed');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="max-w-7xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* Left Configuration */}
      <div className="lg:col-span-4 space-y-4">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold">
            <Sparkles className="h-4 w-4 text-indigo-400" />
            <span>Research Workflow Mode</span>
          </div>
          <select
            aria-label="Research Task"
            value={task}
            onChange={(e) => setTask(e.target.value)}
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs"
          >
            {Object.entries(tasks || {}).map(([k, desc]) => (
              <option key={k} value={k}>
                {k.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
              </option>
            ))}
          </select>
          {tasks?.[task] && <p className="text-xs text-[var(--muted)]">{tasks[task]}</p>}

          <label className="block space-y-1 text-xs pt-2">
            <span className="font-medium">AI Provider</span>
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs"
            >
              <option value="auto">Auto (Gemini → OpenAI → Ollama → Local)</option>
              <option value="gemini">Google Gemini</option>
              <option value="openai">OpenAI-Compatible</option>
              <option value="ollama">Local Ollama</option>
              <option value="local">Offline Local Extractive Engine</option>
            </select>
          </label>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold">
            <BookOpen className="h-4 w-4 text-sky-400" />
            <span>Ground with Project Documents</span>
          </div>
          <div className="max-h-56 overflow-y-auto space-y-1.5">
            {(docs || []).map((d) => (
              <label
                key={d.id}
                className="flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-2)]/50 px-2.5 py-1.5 text-xs cursor-pointer"
              >
                <input
                  type="checkbox"
                  checked={selectedDocs.includes(d.id)}
                  onChange={() => toggleDoc(d.id)}
                />
                <span className="truncate">{d.title}</span>
                <span className="ml-auto text-[10px] uppercase text-[var(--muted)]">{d.doc_type}</span>
              </label>
            ))}
            {(docs || []).length === 0 && (
              <p className="text-xs text-[var(--muted)]">Upload PDFs or notes in My Research to ground responses with page citations.</p>
            )}
          </div>
        </div>
      </div>

      {/* Main Prompt & Output */}
      <div className="lg:col-span-8 space-y-4">
        <form onSubmit={handleRun} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
          <label className="block space-y-1 text-xs">
            <span className="font-semibold text-sm">Research Prompt / Question</span>
            <textarea
              rows={4}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="E.g., Identify key methodological gaps in sparse transformer attention and formulate 3 testable hypotheses..."
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-3 text-sm outline-none focus:border-indigo-500"
            />
          </label>
          <label className="block space-y-1 text-xs">
            <span className="font-medium text-[var(--muted)]">Optional Inline Excerpt / Abstract</span>
            <textarea
              rows={2}
              value={extraContext}
              onChange={(e) => setExtraContext(e.target.value)}
              placeholder="Paste abstract or experimental notes to analyze directly..."
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-2.5 text-xs outline-none focus:border-indigo-500"
            />
          </label>
          <div className="flex items-center justify-between">
            <span className="inline-flex items-center gap-1.5 text-[11px] text-[var(--muted)]">
              <AlertCircle className="h-3.5 w-3.5" />
              Anti-fabrication guard active: never invents DOIs or experimental results.
            </span>
            <button
              type="submit"
              disabled={loading || !prompt.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" />
              {loading ? 'Synthesizing...' : 'Run Research Analysis'}
            </button>
          </div>
        </form>

        {result && (
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-[var(--border)] pb-3 text-xs">
              <span className="font-semibold">
                Output • {result.task.replace(/_/g, ' ').toUpperCase()}
              </span>
              <span className="rounded-full border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-0.5 text-[11px]">
                Provider: {result.provider_used} ({result.model})
              </span>
            </div>

            <div className="whitespace-pre-wrap text-sm leading-relaxed">{result.answer}</div>

            {result.citations.length > 0 && (
              <div className="border-t border-[var(--border)] pt-3 space-y-2">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--muted)]">
                  Source & Page Citations
                </h3>
                <div className="grid gap-2">
                  {result.citations.map((c, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)]/50 p-3 text-xs"
                    >
                      <div className="flex items-center justify-between font-semibold text-indigo-400">
                        <span>
                          [{c.title}, p. {c.page_number}]
                        </span>
                        <span>Score: {c.score}</span>
                      </div>
                      <p className="mt-1 text-[var(--muted)]">{c.excerpt}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
