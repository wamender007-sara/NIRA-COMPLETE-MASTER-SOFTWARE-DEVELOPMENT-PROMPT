import React, { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Sparkles,
  FolderKanban,
  FileText,
  FileEdit,
  Table2,
  Presentation,
  FileArchive,
  Sigma,
  Wand2,
  ShieldCheck,
  BookMarked,
  Database,
  BarChart3,
  GitBranch,
  LayoutTemplate,
  Users,
  Settings,
  Sun,
  Moon,
  Monitor,
  Search,
  LogOut,
  CheckCircle2,
  Menu,
  X,
} from 'lucide-react';
import { useAppStore } from '../store/useAppStore';
import { Modal } from './Modal';

export const NAV_ITEMS = [
  { label: 'Overview', to: '/', icon: LayoutDashboard },
  { label: 'AI Research Assistant', to: '/assistant', icon: Sparkles },
  { label: 'My Research', to: '/research', icon: FolderKanban },
  { label: 'PDF Studio', to: '/pdf', icon: FileText },
  { label: 'Word Studio', to: '/word', icon: FileEdit },
  { label: 'Excel Studio', to: '/excel', icon: Table2 },
  { label: 'Presentation Studio', to: '/presentation', icon: Presentation },
  { label: 'ZIP Manager', to: '/zip', icon: FileArchive },
  { label: 'LaTeX Studio', to: '/latex', icon: Sigma },
  { label: 'AI Humanizer', to: '/humanizer', icon: Wand2 },
  { label: 'Plagiarism Checker', to: '/plagiarism', icon: ShieldCheck },
  { label: 'Citation Manager', to: '/citations', icon: BookMarked },
  { label: 'Knowledge Base', to: '/knowledge', icon: Database },
  { label: 'Data Laboratory', to: '/datalab', icon: BarChart3 },
  { label: 'Diagram Generator', to: '/diagrams', icon: GitBranch },
  { label: 'Templates', to: '/templates', icon: LayoutTemplate },
  { label: 'Team Workspace', to: '/team', icon: Users },
  { label: 'Settings', to: '/settings', icon: Settings },
];

export function AppLayout() {
  const {
    user,
    activeWorkspaceId,
    activeProjectId,
    projects,
    theme,
    autosaveStatus,
    toasts,
    setTheme,
    setActiveWorkspace,
    setActiveProject,
    dismissToast,
    logout,
  } = useAppStore();

  const navigate = useNavigate();
  const [cmdOpen, setCmdOpen] = useState(false);
  const [cmdQuery, setCmdQuery] = useState('');
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCmdOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  const filteredNav = NAV_ITEMS.filter((item) =>
    item.label.toLowerCase().includes(cmdQuery.toLowerCase())
  );

  return (
    <div className="flex h-screen overflow-hidden bg-[var(--bg)] text-[var(--text)]">
      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-[var(--border)] bg-[var(--surface)] transition-transform lg:static lg:translate-x-0 ${
          mobileNavOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between border-b border-[var(--border)] px-4 py-3.5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold text-white shadow">
              N
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight">NIRA</div>
              <div className="text-[10px] text-[var(--muted)]">Research & Academia</div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileNavOpen(false)}
            className="rounded p-1 lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-2.5 py-3 space-y-0.5" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                onClick={() => setMobileNavOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition-colors ${
                    isActive
                      ? 'bg-indigo-600/15 text-indigo-400 border border-indigo-500/30'
                      : 'text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)]'
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-[var(--border)] p-3 text-xs">
          <div className="flex items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="truncate font-medium">{user?.full_name}</div>
              <div className="truncate text-[11px] text-[var(--muted)]">{user?.email}</div>
            </div>
            <button
              type="button"
              onClick={logout}
              title="Sign out"
              aria-label="Sign out"
              className="rounded-lg p-1.5 text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-red-400"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col min-w-0 overflow-hidden">
        {/* Top Bar */}
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border)] bg-[var(--surface)] px-4 py-2.5">
          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={() => setMobileNavOpen(true)}
              className="rounded-lg border border-[var(--border)] p-1.5 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-4 w-4" />
            </button>

            <select
              aria-label="Active Workspace"
              value={activeWorkspaceId}
              onChange={(e) => setActiveWorkspace(e.target.value)}
              className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-1.5 text-xs font-medium"
            >
              {user?.workspaces.map((ws) => (
                <option key={ws.id} value={ws.id}>
                  {ws.name} ({ws.role})
                </option>
              ))}
            </select>

            <select
              aria-label="Active Research Project"
              value={activeProjectId}
              onChange={(e) => setActiveProject(e.target.value)}
              className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-1.5 text-xs font-medium max-w-[220px]"
            >
              {projects.length === 0 ? (
                <option value="">No project selected</option>
              ) : (
                projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))
              )}
            </select>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-1 text-[11px] text-[var(--muted)]">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
              {autosaveStatus}
            </span>

            <button
              type="button"
              onClick={() => setCmdOpen(true)}
              className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-1.5 text-xs text-[var(--muted)] hover:text-[var(--text)]"
            >
              <Search className="h-3.5 w-3.5" />
              <span className="hidden md:inline">Quick Jump</span>
              <kbd className="rounded border border-[var(--border)] px-1 text-[10px]">Ctrl+K</kbd>
            </button>

            <div className="flex items-center rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-0.5">
              <button
                type="button"
                onClick={() => setTheme('light')}
                title="Light theme"
                aria-label="Light theme"
                className={`rounded p-1 ${theme === 'light' ? 'bg-[var(--surface)] text-indigo-500 shadow-xs' : 'text-[var(--muted)]'}`}
              >
                <Sun className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setTheme('dark')}
                title="Dark theme"
                aria-label="Dark theme"
                className={`rounded p-1 ${theme === 'dark' ? 'bg-[var(--surface)] text-indigo-400 shadow-xs' : 'text-[var(--muted)]'}`}
              >
                <Moon className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                onClick={() => setTheme('system')}
                title="System theme"
                aria-label="System theme"
                className={`rounded p-1 ${theme === 'system' ? 'bg-[var(--surface)] text-indigo-400 shadow-xs' : 'text-[var(--muted)]'}`}
              >
                <Monitor className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </header>

        {/* Scrollable Workspace Area */}
        <main className="flex-1 overflow-y-auto p-4 md:p-6">
          <Outlet />
        </main>
      </div>

      {/* Command Palette Modal */}
      <Modal open={cmdOpen} onClose={() => setCmdOpen(false)} title="NIRA Command Palette">
        <div className="space-y-3">
          <input
            type="search"
            autoFocus
            value={cmdQuery}
            onChange={(e) => setCmdQuery(e.target.value)}
            placeholder="Jump to studio or workspace module..."
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-sm outline-none focus:border-indigo-500"
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
            {filteredNav.map((item) => {
              const Icon = item.icon;
              return (
                <button
                  key={item.to}
                  type="button"
                  onClick={() => {
                    navigate(item.to);
                    setCmdOpen(false);
                    setCmdQuery('');
                  }}
                  className="flex items-center gap-2.5 rounded-lg border border-[var(--border)] px-3 py-2 text-left text-xs font-medium hover:bg-[var(--surface-2)]"
                >
                  <Icon className="h-4 w-4 text-indigo-400" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      </Modal>

      {/* Toast Stack */}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm">
        {toasts.map((t) => (
          <div
            key={t.id}
            role="status"
            className={`flex items-center justify-between gap-3 rounded-lg border px-4 py-2.5 text-xs shadow-lg ${
              t.kind === 'error'
                ? 'border-red-500/40 bg-red-950/90 text-red-100'
                : t.kind === 'success'
                ? 'border-emerald-500/40 bg-emerald-950/90 text-emerald-100'
                : 'border-[var(--border)] bg-[var(--surface)] text-[var(--text)]'
            }`}
          >
            <span>{t.message}</span>
            <button type="button" onClick={() => dismissToast(t.id)} aria-label="Dismiss notification">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
