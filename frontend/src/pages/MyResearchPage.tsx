import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  FolderPlus,
  Upload,
  Download,
  History,
  Trash2,
  MessageSquare,
  RotateCcw,
} from 'lucide-react';
import { apiDownload, apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';
import { Modal } from '../components/Modal';

interface DocRecord {
  id: string;
  title: string;
  doc_type: string;
  filename: string;
  size_bytes: number;
  version: number;
  updated_at: string;
}

interface VersionRecord {
  id: string;
  version_number: number;
  summary: string;
  created_at: string;
}

interface CommentRecord {
  id: string;
  author_name: string;
  body: string;
  created_at: string;
}

export function MyResearchPage() {
  const { activeWorkspaceId, activeProjectId, projects, setActiveProject, refreshProjects, notify } =
    useAppStore();

  const [newProjName, setNewProjName] = useState('');
  const [newProjDesc, setNewProjDesc] = useState('');
  const [folderName, setFolderName] = useState('');
  const [dragActive, setDragActive] = useState(false);

  const [historyDoc, setHistoryDoc] = useState<DocRecord | null>(null);
  const [versions, setVersions] = useState<VersionRecord[]>([]);
  const [commentsDoc, setCommentsDoc] = useState<DocRecord | null>(null);
  const [comments, setComments] = useState<CommentRecord[]>([]);
  const [commentBody, setCommentBody] = useState('');

  const { data: docs, refetch: refetchDocs } = useQuery({
    queryKey: ['docs', activeProjectId],
    queryFn: () => apiRequest<DocRecord[]>(`/documents?project_id=${activeProjectId}`),
    enabled: Boolean(activeProjectId),
  });

  const { data: folders, refetch: refetchFolders } = useQuery({
    queryKey: ['folders', activeProjectId],
    queryFn: () => apiRequest<Array<{ id: string; name: string }>>(`/projects/${activeProjectId}/folders`),
    enabled: Boolean(activeProjectId),
  });

  async function handleCreateProject(e: React.FormEvent) {
    e.preventDefault();
    if (!newProjName.trim() || !activeWorkspaceId) return;
    try {
      const p = await apiRequest<{ id: string }>('/projects', {
        method: 'POST',
        body: JSON.stringify({
          workspace_id: activeWorkspaceId,
          name: newProjName.trim(),
          description: newProjDesc.trim(),
        }),
      });
      await refreshProjects();
      setActiveProject(p.id);
      setNewProjName('');
      setNewProjDesc('');
      notify('success', 'Project created.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create project');
    }
  }

  async function handleCreateFolder(e: React.FormEvent) {
    e.preventDefault();
    if (!folderName.trim() || !activeProjectId) return;
    try {
      await apiRequest(`/projects/${activeProjectId}/folders`, {
        method: 'POST',
        body: JSON.stringify({ name: folderName.trim() }),
      });
      setFolderName('');
      refetchFolders();
      notify('success', 'Folder created.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create folder');
    }
  }

  async function uploadFiles(fileList: FileList | null) {
    if (!fileList || !activeProjectId) return;
    for (const file of Array.from(fileList)) {
      const fd = new FormData();
      fd.append('file', file);
      try {
        await apiRequest(`/documents/upload?project_id=${activeProjectId}`, {
          method: 'POST',
          body: fd,
        });
        notify('success', `Uploaded ${file.name}`);
      } catch (err) {
        notify('error', `${file.name}: ${err instanceof Error ? err.message : 'Upload failed'}`);
      }
    }
    refetchDocs();
  }

  async function openHistory(doc: DocRecord) {
    setHistoryDoc(doc);
    const list = await apiRequest<VersionRecord[]>(`/documents/${doc.id}/versions`);
    setVersions(list);
  }

  async function handleRestore(versionId: string) {
    if (!historyDoc) return;
    await apiRequest(`/documents/${historyDoc.id}/versions/${versionId}/restore`, { method: 'POST' });
    notify('success', 'Document version restored.');
    setHistoryDoc(null);
    refetchDocs();
  }

  async function openComments(doc: DocRecord) {
    setCommentsDoc(doc);
    const list = await apiRequest<CommentRecord[]>(`/documents/${doc.id}/comments`);
    setComments(list);
  }

  async function handleAddComment(e: React.FormEvent) {
    e.preventDefault();
    if (!commentsDoc || !commentBody.trim()) return;
    await apiRequest(`/documents/${commentsDoc.id}/comments`, {
      method: 'POST',
      body: JSON.stringify({ body: commentBody.trim() }),
    });
    setCommentBody('');
    const list = await apiRequest<CommentRecord[]>(`/documents/${commentsDoc.id}/comments`);
    setComments(list);
  }

  async function handleDeleteDoc(docId: string) {
    await apiRequest(`/documents/${docId}?permanent=false`, { method: 'DELETE' });
    notify('info', 'Moved document to trash.');
    refetchDocs();
  }

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Projects & Folders */}
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-4">
          <h1 className="text-base font-bold">My Research Projects</h1>
          <form onSubmit={handleCreateProject} className="space-y-2">
            <input
              type="text"
              value={newProjName}
              onChange={(e) => setNewProjName(e.target.value)}
              placeholder="New project name"
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs"
            />
            <input
              type="text"
              value={newProjDesc}
              onChange={(e) => setNewProjDesc(e.target.value)}
              placeholder="Description (optional)"
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs"
            />
            <button
              type="submit"
              className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
            >
              <FolderPlus className="h-3.5 w-3.5" />
              Create Project
            </button>
          </form>

          <div className="space-y-1.5 max-h-56 overflow-y-auto">
            {projects.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => setActiveProject(p.id)}
                className={`w-full rounded-lg border px-3 py-2 text-left text-xs ${
                  p.id === activeProjectId
                    ? 'border-indigo-500/60 bg-indigo-600/10'
                    : 'border-[var(--border)] bg-[var(--surface-2)]/40'
                }`}
              >
                <div className="font-semibold">{p.name}</div>
                <div className="truncate text-[11px] text-[var(--muted)]">{p.description}</div>
              </button>
            ))}
          </div>

          {activeProjectId && (
            <div className="border-t border-[var(--border)] pt-3 space-y-2">
              <div className="text-xs font-semibold">Project Folders ({folders?.length ?? 0})</div>
              <form onSubmit={handleCreateFolder} className="flex gap-1.5">
                <input
                  type="text"
                  value={folderName}
                  onChange={(e) => setFolderName(e.target.value)}
                  placeholder="New folder..."
                  className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-1.5 text-xs"
                />
                <button type="submit" className="rounded-lg border border-[var(--border)] px-2.5 py-1.5 text-xs hover:bg-[var(--surface-2)]">
                  Add
                </button>
              </form>
              <div className="flex flex-wrap gap-1.5">
                {(folders || []).map((f) => (
                  <span key={f.id} className="rounded-full border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-0.5 text-[11px]">
                    {f.name}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Drag & Drop + Document Table */}
        <div className="lg:col-span-2 space-y-4">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              uploadFiles(e.dataTransfer.files);
            }}
            className={`rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
              dragActive ? 'border-indigo-500 bg-indigo-500/10' : 'border-[var(--border)] bg-[var(--surface)]'
            }`}
          >
            <Upload className="mx-auto h-6 w-6 text-indigo-400 mb-2" />
            <p className="text-sm font-medium">Drag & drop research files here</p>
            <p className="text-xs text-[var(--muted)] mt-1">
              Supports PDF, DOCX, XLSX, PPTX, ZIP, CSV, LaTeX (.tex/.bib), Markdown & images
            </p>
            <label className="mt-3 inline-block cursor-pointer rounded-lg bg-[var(--surface-2)] border border-[var(--border)] px-3.5 py-1.5 text-xs font-medium hover:border-indigo-500">
              Browse Files
              <input type="file" multiple className="hidden" onChange={(e) => uploadFiles(e.target.files)} />
            </label>
          </div>

          <div tabIndex={0} role="region" aria-label="Project documents" className="table-wrapper bg-[var(--surface)]">
            <table className="text-xs">
              <thead>
                <tr className="text-left text-[var(--muted)]">
                  <th className="px-4 py-2.5 font-semibold">Document</th>
                  <th className="px-4 py-2.5 font-semibold">Type</th>
                  <th className="px-4 py-2.5 font-semibold">Version</th>
                  <th className="px-4 py-2.5 font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {(docs || []).map((d) => (
                  <tr key={d.id} className="hover:bg-[var(--surface-2)]/40">
                    <td className="px-4 py-2.5 font-medium">{d.title}</td>
                    <td className="px-4 py-2.5 uppercase text-[11px] text-[var(--muted)]">{d.doc_type}</td>
                    <td className="px-4 py-2.5">v{d.version}</td>
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => apiDownload(`/documents/${d.id}/download`, d.filename)}
                          title="Download"
                          className="rounded p-1 hover:bg-[var(--surface-2)]"
                        >
                          <Download className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => openHistory(d)}
                          title="Version history"
                          className="rounded p-1 hover:bg-[var(--surface-2)]"
                        >
                          <History className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => openComments(d)}
                          title="Comments"
                          className="rounded p-1 hover:bg-[var(--surface-2)]"
                        >
                          <MessageSquare className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDeleteDoc(d.id)}
                          title="Move to trash"
                          className="rounded p-1 text-red-400 hover:bg-[var(--surface-2)]"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
                {(docs || []).length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-4 py-6 text-center text-[var(--muted)]">
                      No documents in this project yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Version History Modal */}
      <Modal open={Boolean(historyDoc)} onClose={() => setHistoryDoc(null)} title={`Versions: ${historyDoc?.title || ''}`}>
        <div className="space-y-2">
          {versions.map((v) => (
            <div key={v.id} className="flex items-center justify-between rounded-lg border border-[var(--border)] p-3 text-xs">
              <div>
                <div className="font-semibold">Version {v.version_number}</div>
                <div className="text-[var(--muted)]">{v.summary}</div>
              </div>
              <button
                type="button"
                onClick={() => handleRestore(v.id)}
                className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2.5 py-1 hover:bg-[var(--surface-2)]"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Restore
              </button>
            </div>
          ))}
        </div>
      </Modal>

      {/* Comments Modal */}
      <Modal open={Boolean(commentsDoc)} onClose={() => setCommentsDoc(null)} title={`Comments: ${commentsDoc?.title || ''}`}>
        <div className="space-y-4">
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {comments.map((c) => (
              <div key={c.id} className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)]/40 p-3 text-xs">
                <div className="font-semibold">{c.author_name}</div>
                <p className="mt-1">{c.body}</p>
              </div>
            ))}
            {comments.length === 0 && <p className="text-xs text-[var(--muted)]">No comments yet.</p>}
          </div>
          <form onSubmit={handleAddComment} className="flex gap-2">
            <input
              type="text"
              value={commentBody}
              onChange={(e) => setCommentBody(e.target.value)}
              placeholder="Write a review comment..."
              className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-xs"
            />
            <button type="submit" className="rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white">
              Post
            </button>
          </form>
        </div>
      </Modal>
    </div>
  );
}
