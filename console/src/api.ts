// Thin client for the ResolveLoop API. The key lives in sessionStorage only (cleared when
// the tab closes) and is sent as X-API-Key.

export type Remedy = { kind: string; amount_eur: number; reason: string };

export type QueueItem = {
  thread_id: string;
  case_id: string;
  total_eur: string;
  remedies: Remedy[];
  requested_at: string;
  customer_id: string | null;
  received_date: string | null;
};

export type CaseDetail = {
  thread_id: string;
  case_id: string;
  received_date: string;
  narrative: string;
  triage: { product?: string; issue?: string; flags?: string[]; urgency?: string; summary?: string };
  deadline: { type?: string; due_date?: string };
  evidence: { sql: string | null; rows: Record<string, unknown>[] };
  policies: { citation: string; title: string; text: string }[];
  remedies: Remedy[];
  rationale: string;
  approval_status: string | null;
  paused: boolean;
};

export type Decision = "approved" | "denied";

const KEY = "resolveloop.apiKey";
export const getKey = () => sessionStorage.getItem(KEY) ?? "";
export const setKey = (k: string) => sessionStorage.setItem(KEY, k);
export const clearKey = () => sessionStorage.removeItem(KEY);

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", "X-API-Key": getKey(), ...init.headers },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.json() as Promise<T>;
}

export const api = {
  queue: () => call<QueueItem[]>("/cases?status=pending"),
  detail: (threadId: string) => call<CaseDetail>(`/cases/${encodeURIComponent(threadId)}`),
  decide: (threadId: string, decision: Decision, approver: string, note: string) =>
    call<{ status: string; gate: Record<string, unknown> }>(
      `/approve/${encodeURIComponent(threadId)}`,
      { method: "POST", body: JSON.stringify({ decision, approver, note }) },
    ),
};

export const THRESHOLD = 200;

export const eur = (v: number | string) =>
  new Intl.NumberFormat("en-IE", { style: "currency", currency: "EUR" }).format(Number(v));

export const label = (s?: string) => (s ?? "").replace(/_/g, " ");

export function ago(iso: string): string {
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const h = Math.round(mins / 60);
  return h < 24 ? `${h} h ago` : `${Math.round(h / 24)} d ago`;
}
