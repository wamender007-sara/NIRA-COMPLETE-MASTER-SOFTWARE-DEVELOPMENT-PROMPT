const API_ROOT = (import.meta.env.VITE_API_BASE || '').replace(/\/+$/, '');
const API_BASE = `${API_ROOT}/api/v1`;

export function getStoredToken(): string | null {
  return typeof localStorage !== 'undefined' ? localStorage.getItem('nira_access_token') : null;
}

export function setStoredTokens(access: string, refresh: string) {
  if (typeof localStorage === 'undefined') return;
  localStorage.setItem('nira_access_token', access);
  localStorage.setItem('nira_refresh_token', refresh);
}

export function clearStoredTokens() {
  if (typeof localStorage === 'undefined') return;
  localStorage.removeItem('nira_access_token');
  localStorage.removeItem('nira_refresh_token');
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      msg = data.detail || data.message || msg;
    } catch {
      msg = await res.text() || msg;
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export async function apiRequest<T = unknown>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });
  return handleResponse<T>(res);
}

export async function apiDownload(
  path: string,
  filename: string,
  options: RequestInit = {}
): Promise<void> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has('Authorization')) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let msg = `Download failed (${res.status})`;
    try {
      const data = await res.json();
      msg = data.detail || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  const blob = await res.blob();
  triggerBlobDownload(blob, filename);
}

export function triggerBlobDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function base64ToBlob(b64: string, mime: string): Blob {
  const bin = atob(b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) {
    bytes[i] = bin.charCodeAt(i);
  }
  return new Blob([bytes], { type: mime });
}
