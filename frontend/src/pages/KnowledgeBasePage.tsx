import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Database, Search, Plus, FileCheck2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';

export function KnowledgeBasePage() {
  const { activeProjectId, notify } = useAppStore();
  const [colName, setColName] = useState('');
  const [selectedCol, setSelectedCol] = useState('');
  const [query, setQuery] = useState('');
  const [noteTitle, setNoteTitle] = useState('');
  const [noteBody, setNoteBody] = useState('');
  const [searchRes, setSearchRes] = useState<{
    hits: Array<{ title: string; page_number: number; text: string; score: number }>;
    answer: { answer: string; provider_used: string } | null;
  } | null>(null);

  const { data: collections, refetch: refetchCols } = useQuery({
    queryKey: ['kb-cols', activeProjectId],
    queryFn: () =>
      apiRequest<Array<{ id: string; name: string; chunk_count: number; note_count: number }>>(
        `/knowledge/collections?project_id=${activeProjectId}`
      ),
    enabled: Boolean(activeProjectId),
  });

  const { data: docs } = useQuery({
    queryKey: ['kb-docs', activeProjectId],
    queryFn: () => apiRequest<Array<{ id: string; title: string; doc_type: string }>>(`/documents?project_id=${activeProjectId}`),
    enabled: Boolean(activeProjectId),
  });

  const { data: notes, refetch: refetchNotes } = useQuery({
    queryKey: ['kb-notes', selectedCol],
    queryFn: () =>
      apiRequest<Array<{ id: string; title: string; content_markdown: string }>>(
        `/knowledge/collections/${selectedCol}/notes`
      ),
    enabled: Boolean(selectedCol),
  });

  const activeColId = selectedCol || collections?.[0]?.id || '';

  async function handleCreateCollection(e: React.FormEvent) {
    e.preventDefault();
    if (!colName.trim() || !activeProjectId) return;
    const c = await apiRequest<{ id: string }>('/knowledge/collections', {
      method: 'POST',
      body: JSON.stringify({ project_id: activeProjectId, name: colName.trim() }),
    });
    setColName('');
    setSelectedCol(c.id);
    refetchCols();
    notify('success', 'Knowledge collection created.');
  }

  async function handleIndexDoc(docId: string) {
    if (!activeColId) {
      notify('error', 'Create or select a collection first.');
      return;
    }
    const res = await apiRequest<{ chunks_indexed: number }>(
      `/knowledge/collections/${activeColId}/index-document/${docId}`,
      { method: 'POST' }
    );
    refetchCols();
    notify('success', `Indexed ${res.chunks_indexed} page-aware chunk(s).`);
  }

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!activeColId || !query.trim()) return;
    const res = await apiRequest<typeof searchRes>('/knowledge/search', {
      method: 'POST',
      body: JSON.stringify({ collection_id: activeColId, query, top_k: 5, ask_ai: true }),
    });
    setSearchRes(res);
  }

  async function handleAddNote(e: React.FormEvent) {
    e.preventDefault();
    if (!activeColId || !activeProjectId || !noteTitle.trim()) return;
    await apiRequest('/knowledge/notes', {
      method: 'POST',
      body: JSON.stringify({
        collection_id: activeColId,
        project_id: activeProjectId,
        title: noteTitle.trim(),
        content_markdown: noteBody,
      }),
    });
    setNoteTitle('');
    setNoteBody('');
    refetchNotes();
    notify('success', 'Research note saved.');
  }

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2">
          <Database className="h-5 w-5 text-indigo-400" />
          Research Knowledge Base (Semantic Search & RAG)
        </h1>
        <p className="text-xs text-[var(--muted)]">
          Organize paper collections, index documents into vector embeddings, ask multi-paper questions with page citations & keep research notes.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-4 space-y-4">
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3 text-xs">
            <div className="font-semibold text-sm">Collections</div>
            <form onSubmit={handleCreateCollection} className="flex gap-1.5">
              <input
                type="text"
                value={colName}
                onChange={(e) => setColName(e.target.value)}
                placeholder="New collection..."
                className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-1.5"
              />
              <button type="submit" className="rounded-lg bg-indigo-600 px-3 py-1.5 text-white">
                <Plus className="h-3.5 w-3.5" />
              </button>
            </form>
            <div className="space-y-1.5">
              {(collections || []).map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => setSelectedCol(c.id)}
                  className={`w-full flex items-center justify-between rounded-lg border px-3 py-2 text-left ${
                    activeColId === c.id ? 'border-indigo-500 bg-indigo-600/10' : 'border-[var(--border)]'
                  }`}
                >
                  <span className="font-medium">{c.name}</span>
                  <span className="text-[11px] text-[var(--muted)]">{c.chunk_count} chunks</span>
                </button>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-2 text-xs">
            <div className="font-semibold text-sm">Index Project Documents</div>
            <div className="max-h-56 overflow-y-auto space-y-1.5">
              {(docs || []).map((d) => (
                <div key={d.id} className="flex items-center justify-between rounded-lg border border-[var(--border)] px-2.5 py-1.5">
                  <span className="truncate">{d.title}</span>
                  <button
                    type="button"
                    onClick={() => handleIndexDoc(d.id)}
                    className="inline-flex items-center gap-1 rounded bg-[var(--surface-2)] px-2 py-1 text-[11px] hover:text-indigo-400"
                  >
                    <FileCheck2 className="h-3 w-3" /> Index
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="lg:col-span-8 space-y-4">
          <form onSubmit={handleSearch} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 flex gap-2">
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask across indexed papers or search semantically..."
              className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-sm"
            />
            <button type="submit" className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white">
              <Search className="h-3.5 w-3.5" /> Search & Ask
            </button>
          </form>

          {searchRes && (
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-4">
              {searchRes.answer && (
                <div className="rounded-lg border border-indigo-500/30 bg-indigo-500/5 p-3 text-sm whitespace-pre-wrap">
                  <div className="text-xs font-semibold text-indigo-400 mb-1">
                    Grounded Answer ({searchRes.answer.provider_used})
                  </div>
                  {searchRes.answer.answer}
                </div>
              )}
              <div className="space-y-2">
                <div className="text-xs font-semibold text-[var(--muted)]">Retrieved Vector Chunks</div>
                {searchRes.hits.map((h, idx) => (
                  <div key={idx} className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)]/50 p-3 text-xs">
                    <div className="flex justify-between font-semibold text-indigo-400">
                      <span>[{h.title}, p. {h.page_number}]</span>
                      <span>Similarity: {h.score}</span>
                    </div>
                    <p className="mt-1 text-[var(--muted)]">{h.text}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Research Notes */}
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3 text-xs">
            <div className="font-semibold text-sm">Collection Research Notes</div>
            <form onSubmit={handleAddNote} className="space-y-2">
              <input
                type="text"
                value={noteTitle}
                onChange={(e) => setNoteTitle(e.target.value)}
                placeholder="Note title..."
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5"
              />
              <textarea
                rows={2}
                value={noteBody}
                onChange={(e) => setNoteBody(e.target.value)}
                placeholder="Synthesis notes..."
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-2.5"
              />
              <button type="submit" className="rounded-lg border border-[var(--border)] px-3 py-1.5 font-medium">
                Save Note
              </button>
            </form>
            <div className="space-y-2">
              {(notes || []).map((n) => (
                <div key={n.id} className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)]/40 p-2.5">
                  <div className="font-semibold">{n.title}</div>
                  <p className="text-[var(--muted)] mt-1">{n.content_markdown}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
