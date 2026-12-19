import { create } from 'zustand';
import { apiRequest, clearStoredTokens, getStoredToken, setStoredTokens } from '../api/client';

export interface WorkspaceSummary {
  id: string;
  name: string;
  slug: string;
  role: string;
  retention_days: number;
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  theme_preference: 'light' | 'dark' | 'system';
  ai_usage_tokens: number;
  ai_requests_count: number;
  retention_days: number;
  workspaces: WorkspaceSummary[];
}

export interface ProjectSummary {
  id: string;
  workspace_id: string;
  name: string;
  description: string;
  status: string;
  updated_at: string;
}

export interface ToastItem {
  id: string;
  kind: 'success' | 'error' | 'info';
  message: string;
}

interface AppState {
  user: UserProfile | null;
  authChecked: boolean;
  activeWorkspaceId: string;
  activeProjectId: string;
  projects: ProjectSummary[];
  theme: 'light' | 'dark' | 'system';
  autosaveStatus: string;
  toasts: ToastItem[];
  setTheme: (theme: 'light' | 'dark' | 'system') => void;
  setActiveWorkspace: (wsId: string) => Promise<void>;
  setActiveProject: (projId: string) => void;
  setAutosaveStatus: (status: string) => void;
  notify: (kind: ToastItem['kind'], message: string) => void;
  dismissToast: (id: string) => void;
  hydrateAuth: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string, workspaceName?: string) => Promise<void>;
  logout: () => void;
  refreshProjects: (wsId?: string) => Promise<void>;
}

function applyThemeToDocument(theme: 'light' | 'dark' | 'system') {
  if (typeof document !== 'undefined') {
    const root = document.documentElement;
    if (theme === 'system') {
      root.removeAttribute('data-theme');
    } else {
      root.setAttribute('data-theme', theme);
    }
  }
  if (typeof localStorage !== 'undefined') {
    localStorage.setItem('nira_theme', theme);
  }
}

const initialTheme =
  (typeof localStorage !== 'undefined'
    ? (localStorage.getItem('nira_theme') as 'light' | 'dark' | 'system')
    : null) || 'dark';
applyThemeToDocument(initialTheme);

export const useAppStore = create<AppState>((set, get) => ({
  user: null,
  authChecked: false,
  activeWorkspaceId: '',
  activeProjectId: '',
  projects: [],
  theme: initialTheme,
  autosaveStatus: 'All changes synced',
  toasts: [],

  setTheme: (theme) => {
    applyThemeToDocument(theme);
    set({ theme });
  },

  setAutosaveStatus: (autosaveStatus) => set({ autosaveStatus }),

  notify: (kind, message) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
    set((s) => ({ toasts: [...s.toasts, { id, kind, message }] }));
    setTimeout(() => {
      set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) }));
    }, 4500);
  },

  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),

  refreshProjects: async (wsId) => {
    const workspaceId = wsId || get().activeWorkspaceId;
    if (!workspaceId) return;
    const projects = await apiRequest<ProjectSummary[]>(`/projects?workspace_id=${workspaceId}`);
    const current = get().activeProjectId;
    const validCurrent = projects.some((p) => p.id === current) ? current : (projects[0]?.id || '');
    set({ projects, activeProjectId: validCurrent });
  },

  setActiveWorkspace: async (wsId) => {
    set({ activeWorkspaceId: wsId, activeProjectId: '' });
    await get().refreshProjects(wsId);
  },

  setActiveProject: (projId) => set({ activeProjectId: projId }),

  hydrateAuth: async () => {
    if (!getStoredToken()) {
      set({ authChecked: true, user: null });
      return;
    }
    try {
      const user = await apiRequest<UserProfile>('/auth/me');
      const wsId = user.workspaces[0]?.id || '';
      set({ user, authChecked: true, activeWorkspaceId: wsId });
      if (wsId) await get().refreshProjects(wsId);
    } catch {
      clearStoredTokens();
      set({ user: null, authChecked: true });
    }
  },

  login: async (email, password) => {
    const res = await apiRequest<{ access_token: string; refresh_token: string; user: UserProfile }>(
      '/auth/login',
      { method: 'POST', body: JSON.stringify({ email, password }) }
    );
    setStoredTokens(res.access_token, res.refresh_token);
    const wsId = res.user.workspaces[0]?.id || '';
    set({ user: res.user, authChecked: true, activeWorkspaceId: wsId });
    if (wsId) await get().refreshProjects(wsId);
  },

  register: async (email, fullName, password, workspaceName) => {
    const res = await apiRequest<{ access_token: string; refresh_token: string; user: UserProfile }>(
      '/auth/register',
      {
        method: 'POST',
        body: JSON.stringify({
          email,
          full_name: fullName,
          password,
          workspace_name: workspaceName || undefined,
        }),
      }
    );
    setStoredTokens(res.access_token, res.refresh_token);
    const wsId = res.user.workspaces[0]?.id || '';
    set({ user: res.user, authChecked: true, activeWorkspaceId: wsId });
    if (wsId) await get().refreshProjects(wsId);
  },

  logout: () => {
    clearStoredTokens();
    set({ user: null, activeWorkspaceId: '', activeProjectId: '', projects: [] });
  },
}));
