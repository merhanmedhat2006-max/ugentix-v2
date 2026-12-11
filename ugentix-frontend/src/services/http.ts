/**
 * HTTP client for the UGENTIX backend. Used only by the real*Service files.
 * Base URL comes from VITE_API_URL (default http://localhost:8000). The access token is kept in sessionStorage,
 * or in localStorage when the user ticked "remember me".
 */
/** A page can point the app at another backend before it boots (the Arabic delivery guard does this). */
declare global { interface Window { __UGENTIX_API_URL__?: string } }
export const API_URL: string = (window.__UGENTIX_API_URL__ ?? import.meta.env.VITE_API_URL ?? 'http://localhost:8000')
  .replace(/\/$/, '');

const TOKEN_KEY = 'ugentix_access_token';

export function getToken(): string | null {
  try { return sessionStorage.getItem(TOKEN_KEY) ?? localStorage.getItem(TOKEN_KEY); } catch { return null; }
}

export function setToken(token: string, persist: boolean): void {
  try {
    clearToken();
    (persist ? localStorage : sessionStorage).setItem(TOKEN_KEY, token);
  } catch { /* storage blocked: the user simply has to log in again after a reload */ }
}

export function clearToken(): void {
  try { sessionStorage.removeItem(TOKEN_KEY); localStorage.removeItem(TOKEN_KEY); } catch { /* ignore */ }
}

/** Error body of the backend: {error_code, message, details}. status 0 means the server could not be reached. */
export class HttpError extends Error {
  status: number;
  error_code: string;
  details: Record<string, unknown>;
  constructor(status: number, error_code: string, message: string, details: Record<string, unknown> = {}) {
    super(message);
    this.name = 'HttpError';
    this.status = status;
    this.error_code = error_code;
    this.details = details;
  }
}

interface Options { method?: 'GET' | 'POST' | 'PUT' | 'DELETE'; body?: unknown; auth?: boolean }

export async function api<T>(path: string, { method = 'GET', body, auth = true }: Options = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const token = auth ? getToken() : null;
  if (token) headers.Authorization = `Bearer ${token}`;

  let res: Response;
  try {
    res = await fetch(`${API_URL}/api${path}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
  } catch {
    throw new HttpError(0, 'network_error', 'Cannot reach the server. Check that the backend is running.');
  }
  if (res.status === 204) return undefined as T;

  let data: unknown = null;
  try { data = await res.json(); } catch { /* empty or non-JSON body */ }
  if (!res.ok) {
    const e = (data ?? {}) as { error_code?: string; message?: string; details?: Record<string, unknown> };
    if (res.status === 401 && auth) clearToken();
    throw new HttpError(res.status, e.error_code ?? 'unknown', e.message ?? 'Something went wrong. Please try again.', e.details ?? {});
  }
  return data as T;
}
