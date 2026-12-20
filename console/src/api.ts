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
  customer_id?: string;
  gate?: { action?: string; total_eur?: string; reasons?: string[] };
  executed?: { kind: string; amount_eur: string; approval_ref?: string | null }[];
  draft?: { outcome?: string; reply?: string; citations?: string[] } | null;
  filed_by?: string | null;
};

export type Me = { user_id: string; name: string; role: string; permissions: string[] };

export type CaseStatus = "completed" | "escalated" | "needs_approval" | "approved" | "denied";

export type CaseRun = {
  thread_id: string;
  case_id: string;
  customer_id: string;
  source: "seeded" | "new";
  received_date: string;
  status: CaseStatus;
  outcome: string | null;
  product: string | null;
  issue: string | null;
  flags: string[];
  deadline_type: string | null;
  due_date: string | null;
  total_eur: string | null;
  paid_eur: string;
  cost_usd: string | null;
  seconds: string | null;
  created_at: string;
  updated_at: string;
  approver: string | null;
  approver_id: string | null;
  filed_by: string | null;
  filed_by_name: string | null;
  decision_note: string | null;
  decided_at: string | null;
};

export type Customer = {
  customer_id: string;
  products: string[];
  example_case_id: string | null;
  example_complaint: string | null;
};

export type ResolveResult = { status: "completed" | "needs_approval"; case_id: string; thread_id: string };

export type Decision = "approved" | "denied";

const KEY = "resolveloop.apiKey";
const ME = "resolveloop.me";
export const getKey = () => sessionStorage.getItem(KEY) ?? "";
export const setKey = (k: string) => sessionStorage.setItem(KEY, k);
export const clearKey = () => { sessionStorage.removeItem(KEY); sessionStorage.removeItem(ME); };
export const getMe = (): Me | null => {
  const raw = sessionStorage.getItem(ME);
  return raw ? (JSON.parse(raw) as Me) : null;
};
export const setMe = (m: Me) => sessionStorage.setItem(ME, JSON.stringify(m));
export const can = (me: Me | null, perm: string) => Boolean(me?.permissions.includes(perm));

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
  me: () => call<Me>("/me"),
  queue: () => call<QueueItem[]>("/cases?status=pending"),
  cases: (status: CaseStatus | "all" = "all") => call<CaseRun[]>(`/cases?status=${status}&limit=200`),
  customers: () => call<Customer[]>("/customers"),
  resolve: (customer_id: string, narrative: string, received_date: string) =>
    call<ResolveResult>("/resolve", {
      method: "POST", body: JSON.stringify({ customer_id, narrative, received_date }),
    }),
  detail: (threadId: string) => call<CaseDetail>(`/cases/${encodeURIComponent(threadId)}`),
  // No approver in the body: the API records whoever the key belongs to.
  decide: (threadId: string, decision: Decision, note: string) =>
    call<{ status: string; gate: Record<string, unknown> }>(
      `/approve/${encodeURIComponent(threadId)}`,
      { method: "POST", body: JSON.stringify({ decision, note }) },
    ),
};

export const THRESHOLD = 200;

export const eur = (v: number | string) =>
  new Intl.NumberFormat("en-IE", { style: "currency", currency: "EUR" }).format(Number(v));

export const label = (s?: string | null) => (s ?? "").replace(/_/g, " ");

export const ROLE_LABEL: Record<string, string> = {
  handler: "Handler", approver: "Approver", auditor: "Auditor", operator: "Operator",
};

export const STATUS_LABEL: Record<CaseStatus, string> = {
  completed: "Completed",
  escalated: "Escalated to a handler",
  needs_approval: "Awaiting approval",
  approved: "Approved",
  denied: "Denied",
};

export const today = () => new Date().toISOString().slice(0, 10);

export function ago(iso: string): string {
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const h = Math.round(mins / 60);
  return h < 24 ? `${h} h ago` : `${Math.round(h / 24)} d ago`;
}
