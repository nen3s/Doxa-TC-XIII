const TOKEN_KEY = "doxa_token";

export const tokenStore = {
  get: () => sessionStorage.getItem(TOKEN_KEY),
  set: (token: string) => sessionStorage.setItem(TOKEN_KEY, token),
  clear: () => sessionStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  status: number;
  code?: string;
  constructor(status: number, message: string, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

type Query = Record<string, string | number | boolean | undefined | null>;

export function withQuery(path: string, query: Query = {}) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "") {
      params.set(key, String(value));
    }
  }
  const text = params.toString();
  return text ? `${path}?${text}` : path;
}

async function toApiError(res: Response): Promise<ApiError> {
  const body = await res.json().catch(() => null);
  const message =
    typeof body?.detail === "string"
      ? body.detail
      : typeof body?.message === "string"
        ? body.message
        : res.statusText;
  return new ApiError(res.status, message, body?.code);
}

export function createClient(baseUrl: string) {
  async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const headers = new Headers();
    const token = tokenStore.get();
    if (token) headers.set("Authorization", `Bearer ${token}`);
    if (body !== undefined) headers.set("Content-Type", "application/json");

    const res = await fetch(`${baseUrl}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });

    if (res.status === 401 && path !== "/auth/login") {
      tokenStore.clear();
      if (!window.location.pathname.startsWith("/c/")) {
        window.location.assign("/login");
      }
    }
    if (!res.ok) throw await toApiError(res);
    return (res.status === 204 ? undefined : await res.json()) as T;
  }

  return {
    get: <T>(path: string) => request<T>("GET", path),
    post: <T>(path: string, body?: unknown) => request<T>("POST", path, body),
    put: <T>(path: string, body?: unknown) => request<T>("PUT", path, body),
    patch: <T>(path: string, body?: unknown) => request<T>("PATCH", path, body),
    delete: <T>(path: string) => request<T>("DELETE", path),
  };
}

const API_BASE =
  (import.meta as unknown as { env?: Record<string, string | undefined> }).env?.VITE_API_URL ??
  "http://localhost:8000/api/v1";

const AI_BASE =
  (import.meta as unknown as { env?: Record<string, string | undefined> }).env?.VITE_AI_URL ??
  "http://localhost:8001";

export const api = createClient(API_BASE);
export const aiApi = createClient(AI_BASE);

export const USE_MOCKS =
  (import.meta as unknown as { env?: Record<string, string | undefined> }).env?.VITE_USE_MOCKS ===
  "true";

export const DEMO_MODE =
  (import.meta as unknown as { env?: Record<string, string | undefined> }).env?.VITE_DEMO_MODE !==
  "false";
