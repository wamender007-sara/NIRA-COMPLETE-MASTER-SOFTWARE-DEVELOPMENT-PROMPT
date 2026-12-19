import React, { useState } from 'react';
import { Sparkles, ShieldCheck, Layers, Cpu } from 'lucide-react';
import { useAppStore } from '../store/useAppStore';

export function AuthPage() {
  const { login, register, notify } = useAppStore();
  const [mode, setMode] = useState<'login' | 'register'>('register');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [workspaceName, setWorkspaceName] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      if (mode === 'login') {
        await login(email, password);
      } else {
        await register(email, fullName, password, workspaceName);
      }
      notify('success', 'Welcome to NIRA Research Workspace.');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-[var(--bg)] text-[var(--text)]">
      {/* Left Hero Panel */}
      <div className="hidden lg:flex flex-col justify-between border-r border-[var(--border)] bg-[var(--surface)] p-12">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-lg font-bold text-white shadow-md">
            N
          </div>
          <div>
            <div className="text-lg font-bold tracking-tight">NIRA</div>
            <div className="text-xs text-[var(--muted)]">Neural Intelligence for Research & Academia</div>
          </div>
        </div>

        <div className="space-y-6 max-w-lg">
          <p className="inline-flex items-center gap-2 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-3 py-1 text-xs font-medium text-indigo-400">
            <Sparkles className="h-3.5 w-3.5" />
            From Research Ideas to Intelligent Outcomes.
          </p>
          <h1 className="text-4xl font-bold tracking-tight leading-tight">
            One unified ecosystem for research, documents, LaTeX, data, and verification.
          </h1>
          <div className="grid grid-cols-2 gap-4 pt-2 text-xs">
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-4 space-y-1.5">
              <Layers className="h-4 w-4 text-indigo-400" />
              <div className="font-semibold">5-Format Document Engine</div>
              <p className="text-[var(--muted)]">PDF, Word, Excel, PowerPoint, ZIP & live LaTeX compilation.</p>
            </div>
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-4 space-y-1.5">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
              <div className="font-semibold">Anti-Fabrication Integrity</div>
              <p className="text-[var(--muted)]">Source-grounded RAG citations, Crossref DOI lookup & similarity audit.</p>
            </div>
            <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-4 space-y-1.5 col-span-2">
              <Cpu className="h-4 w-4 text-sky-400" />
              <div className="font-semibold">Dual Local & Cloud Deployment</div>
              <p className="text-[var(--muted)]">Works offline with local AI & SQLite/FS or scales via PostgreSQL, S3, Redis & Gemini/OpenAI.</p>
            </div>
          </div>
        </div>

        <div className="text-xs text-[var(--muted)]">
          Argon2id + JWT RBAC • Untrusted Input Validation • Path-Confined Storage
        </div>
      </div>

      {/* Auth Form */}
      <div className="flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md space-y-6 rounded-2xl border border-[var(--border)] bg-[var(--surface)] p-8 shadow-xl">
          <div className="space-y-1">
            <h2 className="text-2xl font-bold tracking-tight">
              {mode === 'register' ? 'Create Research Workspace' : 'Sign in to NIRA'}
            </h2>
            <p className="text-xs text-[var(--muted)]">
              {mode === 'register'
                ? 'Initialize your encrypted local or cloud research account.'
                : 'Enter your credentials to resume your research workspace.'}
            </p>
          </div>

          <div className="grid grid-cols-2 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-1 text-xs font-medium">
            <button
              type="button"
              onClick={() => setMode('register')}
              className={`rounded-md py-1.5 ${mode === 'register' ? 'bg-[var(--surface)] shadow-xs text-[var(--text)]' : 'text-[var(--muted)]'}`}
            >
              Create Account
            </button>
            <button
              type="button"
              onClick={() => setMode('login')}
              className={`rounded-md py-1.5 ${mode === 'login' ? 'bg-[var(--surface)] shadow-xs text-[var(--text)]' : 'text-[var(--muted)]'}`}
            >
              Sign In
            </button>
          </div>

          {error && (
            <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-400">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === 'register' && (
              <>
                <label className="block space-y-1 text-xs">
                  <span className="font-medium">Full Name</span>
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Dr. Ada Lovelace"
                    className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-sm outline-none focus:border-indigo-500"
                  />
                </label>
                <label className="block space-y-1 text-xs">
                  <span className="font-medium">Research Lab / Workspace Name (Optional)</span>
                  <input
                    type="text"
                    value={workspaceName}
                    onChange={(e) => setWorkspaceName(e.target.value)}
                    placeholder="Computational Sciences Lab"
                    className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-sm outline-none focus:border-indigo-500"
                  />
                </label>
              </>
            )}

            <label className="block space-y-1 text-xs">
              <span className="font-medium">Email Address</span>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="researcher@university.edu"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-sm outline-none focus:border-indigo-500"
              />
            </label>

            <label className="block space-y-1 text-xs">
              <span className="font-medium">Password (8+ characters)</span>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••••••"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-sm outline-none focus:border-indigo-500"
              />
            </label>

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              {loading ? 'Authenticating...' : mode === 'register' ? 'Launch NIRA Workspace' : 'Sign In'}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
