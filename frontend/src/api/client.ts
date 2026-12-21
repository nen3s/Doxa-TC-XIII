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
    this.status = status;
    this.code = code;
  }
}

type Query = Record<string, string | number | boolean | undefined>;

export function withQuery(path: string, query: Query = {}) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== "") params.set(key, String(value));
  }
  const text = params.toString();
  return text ? `${path}?${text}` : path;
}

async function toApiError(res: Response) {
  const body = await res.json().catch(() => null);
  const message =
    typeof body?.detail === "string"
      ? body.detail
      : typeof body?.message === "string"
        ? body.message
        : res.statusText || "Erreur réseau";
  return new ApiError(res.status, message, body?.code);
}

export function createClient(baseUrl: string, { handleUnauthorized = true } = {}) {
  async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const headers = new Headers();
    const token = tokenStore.get();
    if (token && !token.startsWith("mock:")) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    if (body !== undefined) headers.set("Content-Type", "application/json");

    const res = await fetch(`${baseUrl}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });

    if (handleUnauthorized && res.status === 401 && path !== "/auth/login") {
      tokenStore.clear();
      if (window.location.pathname !== "/login") {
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

export const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1";
export const AI_URL = import.meta.env.VITE_AI_URL || "http://localhost:8001";
export const api = createClient(API_URL);
export const publicApi = createClient(API_URL, { handleUnauthorized: false });
export const aiApi = createClient(AI_URL, { handleUnauthorized: false });
export const USE_MOCKS = import.meta.env.VITE_USE_MOCKS !== "false";
export const DEMO_MODE = import.meta.env.VITE_DEMO_MODE !== "false";
