const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1").replace(/\/+$/, "");
const REQUEST_TIMEOUT_MS = 12_000;

export class ApiError extends Error {
  status?: number;
  offline: boolean;
  constructor(message: string, status?: number, offline = false) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.offline = offline;
  }
}

function notifyConnection(online: boolean) {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent("cv-match:api", { detail: { online } }));
  }
}

function readable(value: unknown): string {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map((item) => readable(item)).filter(Boolean).join(" · ");
  if (value && typeof value === "object") {
    const record = value as Record<string, unknown>;
    if (typeof record.msg === "string") return record.msg;
    if (typeof record.message === "string") return record.message;
    if (typeof record.detail === "string" || Array.isArray(record.detail)) return readable(record.detail);
    try { return JSON.stringify(value); } catch { return "Erreur de l’API."; }
  }
  return "Erreur de l’API.";
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  try {
    const response = await fetch(`${API_BASE}${path.startsWith("/") ? path : `/${path}`}`, {
      ...init,
      headers,
      signal: init.signal ?? controller.signal,
      cache: "no-store",
    });
    const raw = await response.text();
    let data: unknown = null;
    if (raw) {
      try { data = JSON.parse(raw); } catch { data = raw; }
    }
    if (!response.ok) {
      const message = data && typeof data === "object" && ("detail" in data || "message" in data)
        ? readable(data)
        : typeof data === "string" && data.trim() ? data : `La requête a échoué (HTTP ${response.status}).`;
      notifyConnection(true);
      throw new ApiError(message, response.status);
    }
    notifyConnection(true);
    return data as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    const message = error instanceof DOMException && error.name === "AbortError"
      ? "Le serveur local ne répond pas dans le délai prévu."
      : "API locale inaccessible. Démarrez le backend local puis réessayez.";
    notifyConnection(false);
    throw new ApiError(message, undefined, true);
  } finally {
    clearTimeout(timeout);
  }
}

export async function healthCheck(): Promise<unknown> {
  const base = API_BASE.replace(/\/api\/v1$/i, "");
  return apiAt(`${base}/health`);
}

async function apiAt(url: string): Promise<unknown> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5_000);
  try {
    const response = await fetch(url, { cache: "no-store", signal: controller.signal });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const result = await response.json().catch(() => null);
    notifyConnection(true);
    return result;
  } catch {
    notifyConnection(false);
    throw new ApiError("API locale inaccessible. Démarrez le backend local puis réessayez.", undefined, true);
  } finally {
    clearTimeout(timeout);
  }
}

export function listFrom<T>(value: unknown): T[] {
  if (Array.isArray(value)) return value as T[];
  if (value && typeof value === "object") {
    const object = value as Record<string, unknown>;
    for (const key of ["items", "data", "results", "candidates", "offers", "analyses"]) {
      if (Array.isArray(object[key])) return object[key] as T[];
    }
  }
  return [];
}

export function responseId(value: unknown): string | number | null {
  if (!value || typeof value !== "object") return null;
  const record = value as Record<string, unknown>;
  const nested = record.offer && typeof record.offer === "object" ? record.offer as Record<string, unknown> : null;
  const id = record.id ?? record.batch_id ?? record.result_id ?? nested?.id;
  return typeof id === "string" || typeof id === "number" ? id : null;
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Une erreur inattendue est survenue.";
}
