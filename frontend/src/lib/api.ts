export type Direction = "xh-en" | "en-xh";

export interface Term {
  id: number;
  xhosa: string;
  english: string;
  part_of_speech: string;
  domain: string;
  notes: string;
  score?: number;
}

export interface TranslateResult {
  id: number;
  translation: string;
  mode: "ai" | "mt" | "glossary-only";
  notes: string[];
  confidence: "high" | "medium" | "low" | null;
  terms: Term[];
}

export interface HistoryItem {
  id: number;
  direction: Direction;
  source_text: string;
  translated_text: string;
  mode: string;
  created_at: string;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    // DRF returns {field: [messages]} or {detail: message}
    const msg =
      data.detail ??
      Object.entries(data)
        .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(" ") : v}`)
        .join("; ");
    throw new Error(msg || `Request failed (${res.status})`);
  }
  return data as T;
}

export const api = {
  translate: (text: string, direction: Direction) =>
    request<TranslateResult>("/api/translate/", { method: "POST", body: JSON.stringify({ text, direction }) }),
  glossary: (q = "") =>
    request<{ count: number; results: Term[] }>(`/api/glossary/?q=${encodeURIComponent(q)}`),
  addTerm: (term: Omit<Term, "id" | "score">) =>
    request<Term>("/api/glossary/", { method: "POST", body: JSON.stringify(term) }),
  history: () => request<HistoryItem[]>("/api/history/"),
  health: () => request<{ ok: boolean; ai: boolean; mt: boolean; engine: "ai" | "opus-mt" | "glossary" }>("/api/health/"),
};
