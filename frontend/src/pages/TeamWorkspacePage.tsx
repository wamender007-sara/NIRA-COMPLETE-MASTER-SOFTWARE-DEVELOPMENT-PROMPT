import React, { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Users, UserPlus, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { useAppStore } from '../store/useAppStore';

interface MemberItem {
  member_id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  joined_at: string;
}

export function TeamWorkspacePage() {
  const { activeWorkspaceId, notify } = useAppStore();
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState('editor');

  const { data: members, refetch } = useQuery({
    queryKey: ['ws-members', activeWorkspaceId],
    queryFn: () => apiRequest<MemberItem[]>(`/workspaces/${activeWorkspaceId}/members`),
    enabled: Boolean(activeWorkspaceId),
  });

  async function handleInvite(e: React.FormEvent) {
    e.preventDefault();
    if (!inviteEmail.trim() || !activeWorkspaceId) return;
    try {
      await apiRequest(`/workspaces/${activeWorkspaceId}/members`, {
        method: 'POST',
        body: JSON.stringify({ email: inviteEmail.trim(), role: inviteRole }),
      });
      setInviteEmail('');
      refetch();
      notify('success', 'Collaborator added to workspace.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Invite failed');
    }
  }

  async function handleRoleChange(memberId: string, role: string) {
    await apiRequest(`/workspaces/${activeWorkspaceId}/members/${memberId}`, {
      method: 'PATCH',
      body: JSON.stringify({ role }),
    });
    refetch();
    notify('success', 'Updated collaborator role.');
  }

  async function handleRemove(memberId: string) {
    await apiRequest(`/workspaces/${activeWorkspaceId}/members/${memberId}`, { method: 'DELETE' });
    refetch();
    notify('info', 'Removed collaborator.');
  }

  return (
    <div className="max-w-5xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2">
          <Users className="h-5 w-5 text-indigo-400" />
          Team Workspace & RBAC Permissions
        </h1>
        <p className="text-xs text-[var(--muted)]">
          Manage shared research collaborators with role-based access control (Owner, Admin, Editor, Viewer).
        </p>
      </div>

      <form onSubmit={handleInvite} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 flex flex-col sm:flex-row gap-3 text-xs">
        <input
          type="email"
          required
          value={inviteEmail}
          onChange={(e) => setInviteEmail(e.target.value)}
          placeholder="Collaborator registered email..."
          className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
        />
        <select
          value={inviteRole}
          onChange={(e) => setInviteRole(e.target.value)}
          className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
        >
          <option value="viewer">Viewer (read & comment)</option>
          <option value="editor">Editor (create & edit)</option>
          <option value="admin">Admin (manage members)</option>
        </select>
        <button type="submit" className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 font-semibold text-white">
          <UserPlus className="h-3.5 w-3.5" /> Add Member
        </button>
      </form>

      <div tabIndex={0} role="region" aria-label="Workspace members" className="table-wrapper bg-[var(--surface)]">
        <table className="text-xs">
          <thead>
            <tr className="text-left text-[var(--muted)]">
              <th className="px-4 py-2.5">Researcher</th>
              <th className="px-4 py-2.5">Email</th>
              <th className="px-4 py-2.5">Role</th>
              <th className="px-4 py-2.5">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {(members || []).map((m) => (
              <tr key={m.member_id}>
                <td className="px-4 py-2.5 font-medium">{m.full_name}</td>
                <td className="px-4 py-2.5 text-[var(--muted)]">{m.email}</td>
                <td className="px-4 py-2.5">
                  {m.role === 'owner' ? (
                    <span className="rounded bg-indigo-500/15 px-2 py-0.5 font-semibold text-indigo-400">Owner</span>
                  ) : (
                    <select
                      value={m.role}
                      onChange={(e) => handleRoleChange(m.member_id, e.target.value)}
                      className="rounded border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1"
                    >
                      <option value="viewer">viewer</option>
                      <option value="editor">editor</option>
                      <option value="admin">admin</option>
                    </select>
                  )}
                </td>
                <td className="px-4 py-2.5">
                  {m.role !== 'owner' && (
                    <button
                      type="button"
                      onClick={() => handleRemove(m.member_id)}
                      className="rounded p-1 text-red-400 hover:bg-[var(--surface-2)]"
                      title="Remove member"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
