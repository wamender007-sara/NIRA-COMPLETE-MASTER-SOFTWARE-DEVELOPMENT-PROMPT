import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Settings, Shield, Download, Trash2, Cpu } from 'lucide-react';
import { apiDownload, apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';
import { Modal } from '../components/Modal';

export function SettingsPage() {
  const { user, activeWorkspaceId, theme, setTheme, logout, notify } = useAppStore();
  const [retentionDays, setRetentionDays] = useState(user?.retention_days ?? 365);
  const [deleteOpen, setDeleteOpen] = useState(false);

  const { data: providers } = useQuery({
    queryKey: ['ai-providers'],
    queryFn: () =>
      apiRequest<{
        default_provider: string;
        providers: Record<string, { configured: boolean; reachable?: boolean; model: string }>;
      }>('/ai/providers'),
  });

  const { data: audits } = useQuery({
    queryKey: ['audit-logs'],
    queryFn: () => apiRequest<Array<{ id: string; event_type: string; ip_address: string; created_at: string }>>('/auth/audit-logs'),
  });

  async function handleSaveRetention(e: React.FormEvent) {
    e.preventDefault();
    await apiRequest('/auth/me', {
      method: 'PATCH',
      body: JSON.stringify({ theme_preference: theme, retention_days: retentionDays }),
    });
    notify('success', 'Settings and data retention policy updated.');
  }

  async function handlePermanentDelete() {
    await apiRequest('/auth/me', { method: 'DELETE' });
    setDeleteOpen(false);
    logout();
    notify('info', 'Account and owned data permanently deleted.');
  }

  return (
    <div className="max-w-5xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2">
          <Settings className="h-5 w-5 text-indigo-400" />
          Workspace Settings, AI Providers & Security
        </h1>
        <p className="text-xs text-[var(--muted)]">
          Configure appearance, AI adapters, retention policies, local backups, and review security audit logs.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5 text-xs">
        <form onSubmit={handleSaveRetention} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
          <div className="font-semibold text-sm">Preferences & Data Retention</div>
          <label className="block space-y-1">
            <span>Theme</span>
            <select
              value={theme}
              onChange={(e) => setTheme(e.target.value as typeof theme)}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
            >
              <option value="dark">Dark</option>
              <option value="light">Light</option>
              <option value="system">System Preference</option>
            </select>
          </label>
          <label className="block space-y-1">
            <span>Document Retention Policy (Days)</span>
            <input
              type="number"
              min={1}
              max={3650}
              value={retentionDays}
              onChange={(e) => setRetentionDays(Number(e.target.value))}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
            />
          </label>
          <button type="submit" className="rounded-lg bg-indigo-600 px-4 py-2 font-semibold text-white">
            Save Preferences
          </button>
        </form>

        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3">
          <div className="font-semibold text-sm flex items-center gap-1.5">
            <Cpu className="h-4 w-4 text-sky-400" />
            AI Provider Adapters
          </div>
          <div className="space-y-2">
            {Object.entries(providers?.providers || {}).map(([name, info]) => (
              <div key={name} className="flex items-center justify-between rounded-lg border border-[var(--border)] bg-[var(--surface-2)]/50 px-3 py-2">
                <div>
                  <span className="font-semibold uppercase">{name}</span>{' '}
                  <span className="text-[var(--muted)]">({info.model})</span>
                </div>
                <span className={info.configured && info.reachable !== false ? 'text-emerald-400' : 'text-[var(--muted)]'}>
                  {info.configured && info.reachable !== false ? 'Ready' : 'Not Configured / Offline'}
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-3 text-xs">
        <div className="font-semibold text-sm flex items-center gap-1.5">
          <Shield className="h-4 w-4 text-emerald-400" />
          Backup, Audit Logs & Permanent Deletion
        </div>
        <div className="flex flex-wrap gap-3">
          {activeWorkspaceId && (
            <button
              type="button"
              onClick={() => apiDownload(`/workspaces/${activeWorkspaceId}/backup`, 'nira_local_backup.zip')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
            >
              <Download className="h-3.5 w-3.5" /> Export Local Storage Backup (ZIP)
            </button>
          )}
          <button
            type="button"
            onClick={() => setDeleteOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-red-400"
          >
            <Trash2 className="h-3.5 w-3.5" /> Permanently Delete Account
          </button>
        </div>

        <div className="pt-2 space-y-1 max-h-48 overflow-y-auto">
          <div className="font-semibold text-[var(--muted)]">Recent Security Audit Events</div>
          {(audits || []).map((a) => (
            <div key={a.id} className="flex justify-between border-b border-[var(--border)]/50 py-1">
              <span className="font-mono">{a.event_type}</span>
              <span className="text-[var(--muted)]">{a.created_at}</span>
            </div>
          ))}
        </div>
      </div>

      <Modal open={deleteOpen} onClose={() => setDeleteOpen(false)} title="Permanently Delete Account?">
        <div className="space-y-4 text-xs">
          <p className="text-[var(--muted)]">
            This permanently deletes your account, owned workspaces, projects, and stored files. This action cannot be undone.
          </p>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setDeleteOpen(false)}
              autoFocus
              className="rounded-lg border border-[var(--border)] px-3 py-1.5"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={handlePermanentDelete}
              className="rounded-lg bg-red-600 px-3 py-1.5 font-semibold text-white"
            >
              Permanently Delete
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
