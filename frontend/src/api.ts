import { ApiError } from "./apiError";
import type { Options, Job, HistoryItem, HistoryDetail, LogEntry, JobStatus, JobResult } from "./types";

// En mode VITE_MOCK=1, toutes les fonctions ci-dessous délèguent à src/mock.ts,
// chargé paresseusement pour ne jamais alourdir le bundle de production.
const MOCK = import.meta.env.VITE_MOCK === "1";

let mockModule: typeof import("./mock") | null = null;
async function mock() {
  if (!mockModule) mockModule = await import("./mock");
  return mockModule;
}

async function parseJson<T>(res: Response): Promise<T> {
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

async function handle<T>(res: Response): Promise<T> {
  if (res.ok) return parseJson<T>(res);
  let detail: string | undefined;
  let code: string | undefined;
  try {
    const data = (await res.json()) as { detail?: string; code?: string };
    detail = data.detail;
    code = data.code;
  } catch {
    // corps non JSON ou vide, on garde le message par défaut
  }
  const retryHeader = res.headers.get("Retry-After");
  throw new ApiError(res.status, detail, retryHeader ? Number(retryHeader) : undefined, code);
}

export async function login(code: string): Promise<{ ok: true }> {
  if (MOCK) return (await mock()).mockLogin(code);
  const res = await fetch("/api/auth", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ code }),
  });
  return handle(res);
}

export async function logout(): Promise<{ ok: true }> {
  if (MOCK) return (await mock()).mockLogout();
  const res = await fetch("/api/logout", { method: "POST", credentials: "same-origin" });
  return handle(res);
}

export async function fetchOptions(): Promise<Options> {
  if (MOCK) return (await mock()).mockOptions();
  const res = await fetch("/api/options", { credentials: "same-origin" });
  return handle(res);
}

export async function createJobFromUrl(
  url: string,
  style: string,
  language: string,
): Promise<{ id: string; status: string }> {
  if (MOCK) return (await mock()).mockCreateJob({ url, style, language });
  const res = await fetch("/api/jobs", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url, style, language }),
  });
  return handle(res);
}

export async function createJobFromFile(
  file: File,
  style: string,
  language: string,
): Promise<{ id: string; status: string }> {
  if (MOCK) return (await mock()).mockCreateJob({ file, style, language });
  const form = new FormData();
  form.append("file", file);
  form.append("style", style);
  form.append("language", language);
  const res = await fetch("/api/jobs", { method: "POST", credentials: "same-origin", body: form });
  return handle(res);
}

export async function fetchJob(id: string): Promise<Job> {
  if (MOCK) return (await mock()).mockFetchJob(id);
  const res = await fetch(`/api/jobs/${id}`, { credentials: "same-origin" });
  return handle(res);
}

export async function fetchHistory(): Promise<HistoryItem[]> {
  if (MOCK) return (await mock()).mockHistory();
  const res = await fetch("/api/history", { credentials: "same-origin" });
  return handle(res);
}

export async function fetchHistoryDetail(id: string): Promise<HistoryDetail> {
  if (MOCK) return (await mock()).mockHistoryDetail(id);
  const res = await fetch(`/api/history/${id}`, { credentials: "same-origin" });
  return handle(res);
}

export interface JobEventHandlers {
  onLog: (log: LogEntry) => void;
  onStatus: (status: JobStatus) => void;
  onDone: (result: JobResult) => void;
  // `code` optionnel (ex. "too_long") permet d'afficher un message dédié.
  onError: (error: string, code?: string) => void;
}

export interface JobEventSource {
  close: () => void;
}

export async function openJobEvents(
  id: string,
  since: number,
  handlers: JobEventHandlers,
): Promise<JobEventSource> {
  if (MOCK) return (await mock()).mockOpenEvents(id, since, handlers);

  const es = new EventSource(`/api/jobs/${id}/events?since=${since}`, { withCredentials: true });

  es.addEventListener("log", (event) => {
    const data = JSON.parse((event as MessageEvent).data) as LogEntry;
    handlers.onLog(data);
  });
  es.addEventListener("status", (event) => {
    const data = JSON.parse((event as MessageEvent).data) as { status: JobStatus };
    handlers.onStatus(data.status);
  });
  es.addEventListener("done", (event) => {
    const data = JSON.parse((event as MessageEvent).data) as JobResult;
    handlers.onDone(data);
    es.close();
  });
  es.addEventListener("error", (event) => {
    const me = event as MessageEvent;
    if (me.data) {
      try {
        const data = JSON.parse(me.data) as { error?: string; code?: string };
        handlers.onError(data.error ?? "Erreur inconnue.", data.code);
      } catch {
        handlers.onError("Erreur inconnue.");
      }
      es.close();
    }
    // Sans `data`, c'est une erreur de connexion native : EventSource retente seul.
  });

  return { close: () => es.close() };
}
