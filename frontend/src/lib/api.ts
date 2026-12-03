const STORAGE_TOKEN_KEY = "eduprimary_access_token";
const STORAGE_REFRESH_KEY = "eduprimary_refresh_token";
const STORAGE_USER_KEY = "eduprimary_user";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(STORAGE_TOKEN_KEY);
}

export function getStoredUser<T = unknown>(): T | null {
  if (typeof window === "undefined") return null;
  const raw = window.localStorage.getItem(STORAGE_USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as T;
  } catch {
    return null;
  }
}

export function saveStoredSession(accessToken: string, user: unknown, refreshToken?: string | null) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(STORAGE_TOKEN_KEY, accessToken);
  window.localStorage.setItem(STORAGE_USER_KEY, JSON.stringify(user));
  if (refreshToken) {
    window.localStorage.setItem(STORAGE_REFRESH_KEY, refreshToken);
  }
}

export function clearStoredSession() {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(STORAGE_TOKEN_KEY);
  window.localStorage.removeItem(STORAGE_REFRESH_KEY);
  window.localStorage.removeItem(STORAGE_USER_KEY);
}

export function getApiBaseUrl(): string {
  if (typeof window !== "undefined") {
    return ""; // Use Next.js rewrite /api/v1/* in browser to stay same-origin over HTTPS/Tunnel
  }
  return process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
}

export function getWsUrl(token: string): string {
  if (typeof window === "undefined") return "";
  const configured = process.env.NEXT_PUBLIC_WS_URL;
  if (configured && window.location.hostname === "localhost") {
    return `${configured}/ws/v1/realtime?token=${encodeURIComponent(token)}`;
  }
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.hostname === "localhost" ? "localhost:8000" : window.location.host;
  return `${proto}//${host}/ws/v1/realtime?token=${encodeURIComponent(token)}`;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiRequest<T = unknown>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    token?: string | null;
    isFormData?: boolean;
  } = {}
): Promise<T> {
  const token = options.token !== undefined ? options.token : getStoredToken();
  const headers: Record<string, string> = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  let bodyInit: BodyInit | undefined;
  if (options.body !== undefined) {
    if (options.isFormData && options.body instanceof FormData) {
      bodyInit = options.body;
    } else {
      headers["Content-Type"] = "application/json";
      bodyInit = JSON.stringify(options.body);
    }
  }

  const url = `${getApiBaseUrl()}${path}`;
  const response = await fetch(url, {
    method: options.method || "GET",
    headers,
    body: bodyInit,
    cache: "no-store",
  });

  if (!response.ok) {
    let detail = `Lỗi hệ thống (${response.status})`;
    try {
      const errJson = await response.json();
      detail = errJson.detail || errJson.message || detail;
    } catch {
      // ignore parse failure
    }
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export async function downloadBlob(path: string, filename: string) {
  const token = getStoredToken();
  const resp = await fetch(`${getApiBaseUrl()}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!resp.ok) {
    throw new ApiError(resp.status, "Không thể tải tệp báo cáo.");
  }
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
