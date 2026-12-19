import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  FolderPlus,
  FileText,
  Sparkles,
  Sigma,
  BarChart3,
  HardDrive,
  Cpu,
  Clock,
  ArrowRight,
  Activity,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';

interface OverviewResponse {
  edition: string;
  storage_backend: string;
  stats: {
    projects_count: number;
    documents_count: number;
    storage_used_bytes: number;
    ai_usage_tokens: number;
    ai_requests_count: number;
  };
  recent_projects: Array<{ id: string; name: string; description: string; status: string; updated_at: string }>;
  recent_documents: Array<{ id: string; title: string; doc_type: string; filename: string; size_bytes: number; updated_at: string }>;
  recent_activity: Array<{ id: string; user_name: string; action: string; created_at: string }>;
  processing_jobs: Array<{ id: string; job_type: string; status: string; progress_pct: number; error_message: string }>;
}

export function OverviewPage() {
  const { user, activeWorkspaceId, refreshProjects, setActiveProject, notify } = useAppStore();
  const navigate = useNavigate();
  const [newProjName, setNewProjName] = useState('');
  const [creating, setCreating] = useState(false);

  const { data, refetch } = useQuery({
    queryKey: ['overview', activeWorkspaceId],
    queryFn: () => apiRequest<OverviewResponse>(`/workspaces/${activeWorkspaceId}/overview`),
    enabled: Boolean(activeWorkspaceId),
  });

  async function handleQuickProject(e: React.FormEvent) {
    e.preventDefault();
    if (!newProjName.trim() || !activeWorkspaceId) return;
    setCreating(true);
    try {
      const created = await apiRequest<{ id: string }>('/projects', {
        method: 'POST',
        body: JSON.stringify({
          workspace_id: activeWorkspaceId,
          name: newProjName.trim(),
          description: 'Created from NIRA Overview quick-create',
        }),
      });
      await refreshProjects();
      setActiveProject(created.id);
      setNewProjName('');
      notify('success', 'Research project created.');
      refetch();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create project');
    } finally {
      setCreating(false);
    }
  }

  const fmtBytes = (b: number) => {
    if (b < 1024) return `${b} B`;
    if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
    return `${(b / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      {/* Welcome Banner */}
      <section className="rounded-2xl border border-[var(--border)] bg-gradient-to-br from-indigo-600/15 via-[var(--surface)] to-sky-500/10 p-6">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2 text-xs font-medium text-indigo-400">
              <Sparkles className="h-3.5 w-3.5" />
              <span>NIRA {data?.edition?.toUpperCase() || 'LOCAL'} EDITION • {data?.storage_backend?.toUpperCase() || 'LOCAL'} STORAGE</span>
            </div>
            <h1 className="text-2xl font-bold tracking-tight">
              Welcome back, {user?.full_name}
            </h1>
            <p className="text-sm text-[var(--muted)]">
              From Research Ideas to Intelligent Outcomes — launch any studio or continue your active manuscript.
            </p>
          </div>

          <form onSubmit={handleQuickProject} className="flex items-center gap-2">
            <input
              type="text"
              value={newProjName}
              onChange={(e) => setNewProjName(e.target.value)}
              placeholder="New project title..."
              className="rounded-lg border border-[var(--border)] bg-[var(--surface)] px-3 py-2 text-xs outline-none focus:border-indigo-500"
            />
            <button
              type="submit"
              disabled={creating}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              <FolderPlus className="h-3.5 w-3.5" />
              Quick Create
            </button>
          </form>
        </div>
      </section>

      {/* Metrics Cards */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
          <div className="flex items-center justify-between text-xs text-[var(--muted)]">
            <span>Research Projects</span>
            <FolderPlus className="h-4 w-4 text-indigo-400" />
          </div>
          <div className="mt-2 text-2xl font-bold">{data?.stats.projects_count ?? 0}</div>
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
          <div className="flex items-center justify-between text-xs text-[var(--muted)]">
            <span>Workspace Documents</span>
            <FileText className="h-4 w-4 text-sky-400" />
          </div>
          <div className="mt-2 text-2xl font-bold">{data?.stats.documents_count ?? 0}</div>
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
          <div className="flex items-center justify-between text-xs text-[var(--muted)]">
            <span>Storage Usage</span>
            <HardDrive className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-bold">{fmtBytes(data?.stats.storage_used_bytes ?? 0)}</div>
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4">
          <div className="flex items-center justify-between text-xs text-[var(--muted)]">
            <span>AI Usage (Requests / Tokens)</span>
            <Cpu className="h-4 w-4 text-amber-400" />
          </div>
          <div className="mt-2 text-2xl font-bold">
            {data?.stats.ai_requests_count ?? 0}{' '}
            <span className="text-xs font-normal text-[var(--muted)]">
              ({data?.stats.ai_usage_tokens ?? 0} tok)
            </span>
          </div>
        </div>
      </section>

      {/* Quick Launch Studios & Templates */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          { title: 'AI Research Assistant', desc: 'Formulate questions, gaps & grounded syntheses', to: '/assistant', icon: Sparkles },
          { title: 'LaTeX Scientific Studio', desc: 'Monaco TeX editor + live PDF preview', to: '/latex', icon: Sigma },
          { title: 'PDF & Document Studios', desc: 'PDF, Word, Excel, PowerPoint & ZIP engines', to: '/pdf', icon: FileText },
          { title: 'Scientific Data Lab', desc: 'EDA, SciPy stats, cleaning & charts', to: '/datalab', icon: BarChart3 },
        ].map((card) => {
          const Icon = card.icon;
          return (
            <button
              key={card.to}
              type="button"
              onClick={() => navigate(card.to)}
              className="group flex flex-col justify-between rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 text-left hover:border-indigo-500/50 transition-colors"
            >
              <div>
                <Icon className="h-5 w-5 text-indigo-400 mb-2" />
                <div className="text-sm font-semibold">{card.title}</div>
                <p className="mt-1 text-xs text-[var(--muted)]">{card.desc}</p>
              </div>
              <div className="mt-3 flex items-center gap-1 text-xs font-medium text-indigo-400">
                <span>Open Studio</span>
                <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
              </div>
            </button>
          );
        })}
      </section>

      {/* Recent Projects, Recent Documents, Activity & Jobs */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Recent Projects</h2>
            <button type="button" onClick={() => navigate('/research')} className="text-xs text-indigo-400 hover:underline">
              View all
            </button>
          </div>
          <div className="space-y-2">
            {(data?.recent_projects || []).map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  setActiveProject(p.id);
                  navigate('/research');
                }}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)]/50 p-3 text-left hover:border-indigo-500/40"
              >
                <div className="text-xs font-semibold">{p.name}</div>
                <div className="truncate text-[11px] text-[var(--muted)]">{p.description || 'Research project'}</div>
              </button>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Recent Documents</h2>
            <span className="text-xs text-[var(--muted)]">{data?.recent_documents.length ?? 0} latest</span>
          </div>
          <div className="space-y-2">
            {(data?.recent_documents || []).slice(0, 5).map((d) => (
              <div
                key={d.id}
                className="flex items-center justify-between rounded-lg border border-[var(--border)] bg-[var(--surface-2)]/50 px-3 py-2 text-xs"
              >
                <div className="min-w-0">
                  <div className="truncate font-medium">{d.title}</div>
                  <div className="text-[11px] text-[var(--muted)]">
                    {d.doc_type.toUpperCase()} • {fmtBytes(d.size_bytes)}
                  </div>
                </div>
              </div>
            ))}
            {(data?.recent_documents || []).length === 0 && (
              <p className="text-xs text-[var(--muted)]">No documents created yet. Open any Studio to generate or upload.</p>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold flex items-center gap-1.5">
              <Activity className="h-4 w-4 text-emerald-400" />
              Research Activity & Jobs
            </h2>
          </div>
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {(data?.recent_activity || []).slice(0, 6).map((a) => (
              <div key={a.id} className="flex items-start gap-2 text-xs border-b border-[var(--border)]/50 pb-2">
                <Clock className="h-3.5 w-3.5 text-[var(--muted)] mt-0.5 shrink-0" />
                <div>
                  <span className="font-medium">{a.user_name}:</span>{' '}
                  <span className="text-[var(--muted)]">{a.action}</span>
                </div>
              </div>
            ))}
            {(data?.processing_jobs || []).slice(0, 3).map((j) => (
              <div key={j.id} className="rounded border border-[var(--border)] px-2.5 py-1.5 text-[11px] flex items-center justify-between">
                <span>{j.job_type}</span>
                <span className={j.status === 'failed' ? 'text-red-400' : 'text-emerald-400'}>
                  {j.status} ({j.progress_pct}%)
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
