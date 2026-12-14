export type ApiErrorShape = {
  error?: { code?: string; message?: string; request_id?: string; details?: unknown[] };
};

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;

  constructor(status: number, code: string, message: string, requestId?: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

const configuredBase = import.meta.env.VITE_API_BASE_URL?.trim();
export const API_BASE_URL = (configuredBase || 'http://localhost:8000/api/v1').replace(/\/$/, '');

let accessToken: string | null = null;
let refreshPromise: Promise<boolean> | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

function csrfCookie(): string | undefined {
  if (typeof document === 'undefined') return undefined;
  const item = document.cookie.split('; ').find((cookie) => cookie.startsWith('aiwg_csrf='));
  return item ? decodeURIComponent(item.slice('aiwg_csrf='.length)) : undefined;
}

async function refreshAccessToken(): Promise<boolean> {
  if (refreshPromise) return refreshPromise;
  const csrf = csrfCookie();
  if (!csrf) return false;

  refreshPromise = (async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'X-CSRF-Token': csrf, Accept: 'application/json' },
      });
      if (response.status === 429) {
        throw new ApiError(429, 'refresh_limit', 'Session refresh is temporarily limited. Wait a minute and try again.');
      }
      if (!response.ok) {
        setAccessToken(null);
        return false;
      }
      const tokenResponse = (await response.json()) as { access_token?: unknown };
      if (typeof tokenResponse.access_token !== 'string') {
        setAccessToken(null);
        return false;
      }
      setAccessToken(tokenResponse.access_token);
      return true;
    } catch (error) {
      setAccessToken(null);
      if (error instanceof ApiError) throw error;
      throw new ApiError(0, 'offline', 'We couldn’t reconnect to your account. Check your connection and try again.');
    }
  })().finally(() => {
    refreshPromise = null;
  });
  return refreshPromise;
}

async function parseError(response: Response): Promise<ApiError> {
  try {
    const payload = (await response.json()) as ApiErrorShape;
    const detail = payload.error;
    const code = detail?.code || 'request_failed';
    const message = detail?.message || 'The request could not be completed.';
    return new ApiError(response.status, code, message, detail?.request_id);
  } catch {
    return new ApiError(response.status, 'request_failed', 'The request could not be completed.');
  }
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
  options: { retryAuth?: boolean } = {},
): Promise<T> {
  const { retryAuth = true } = options;
  const headers = new Headers(init.headers);
  headers.set('Accept', 'application/json');
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`);

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path.startsWith('/') ? path : `/${path}`}`, {
      ...init,
      headers,
      credentials: 'include',
    });
  } catch {
    throw new ApiError(0, 'network_unavailable', 'The service could not be reached. Check your connection and try again.');
  }

  if (response.status === 401 && retryAuth && !path.startsWith('/auth/')) {
    if (await refreshAccessToken()) return apiRequest<T>(path, init, { retryAuth: false });
    setAccessToken(null);
  }
  if (!response.ok) throw await parseError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export async function loginRequest(email: string, password: string): Promise<void> {
  const response = await apiRequest<{ access_token: string }>(
    '/auth/login',
    { method: 'POST', body: JSON.stringify({ email, password }) },
    { retryAuth: false },
  );
  setAccessToken(response.access_token);
}

export async function registerRequest(payload: { email: string; display_name: string; password: string }): Promise<void> {
  await apiRequest('/auth/register', { method: 'POST', body: JSON.stringify(payload) }, { retryAuth: false });
}

export async function getCurrentUser<T>(): Promise<T> {
  return apiRequest<T>('/auth/me');
}

export async function loadUserPreferences<T>(): Promise<T> {
  return apiRequest<T>('/me/preferences');
}

export async function saveOnboardingPreference<T>(value: T): Promise<void> {
  await apiRequest('/me/preferences/onboarding', {
    method: 'PUT',
    body: JSON.stringify({ value }),
  });
}

export async function restoreSession<TUser, TPreferences>(): Promise<{ user: TUser; preferences: TPreferences } | null> {
  if (!(await refreshAccessToken())) return null;
  try {
    const [user, preferences] = await Promise.all([getCurrentUser<TUser>(), loadUserPreferences<TPreferences>()]);
    return { user, preferences };
  } catch {
    setAccessToken(null);
    return null;
  }
}

export async function logoutRequest(): Promise<void> {
  const performLogout = () => {
    const csrf = csrfCookie();
    return apiRequest<void>(
      '/auth/logout',
      { method: 'POST', headers: csrf ? { 'X-CSRF-Token': csrf } : undefined },
      { retryAuth: false },
    );
  };
  try {
    try {
      await performLogout();
    } catch (error) {
      if (error instanceof ApiError && error.status === 401 && await refreshAccessToken()) await performLogout();
      else throw error;
    }
  } finally {
    setAccessToken(null);
  }
}
