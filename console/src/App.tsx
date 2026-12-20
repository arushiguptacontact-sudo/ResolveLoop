import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  CaseDetail,
  CaseRun,
  CaseStatus,
  Customer,
  Decision,
  Me,
  QueueItem,
  ROLE_LABEL,
  STATUS_LABEL,
  THRESHOLD,
  ago,
  api,
  can,
  clearKey,
  eur,
  getKey,
  getMe,
  label,
  setKey,
  setMe,
  today,
} from "./api";

export default function App() {
  const [me, setMeState] = useState<Me | null>(getKey() ? getMe() : null);
  if (!me) return <KeyGate onReady={(m) => { setMe(m); setMeState(m); }} />;
  return <Desk me={me} onSignOut={() => { clearKey(); setMeState(null); }} />;
}

/* ------------------------------------------------------------------ key entry */

function KeyGate({ onReady }: { onReady: (me: Me) => void }) {
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setKey(value.trim());
    try {
      onReady(await api.me());
    } catch (err) {
      clearKey();
      setError(err instanceof ApiError && err.status === 401
        ? "That key was not accepted."
        : "The service could not be reached.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="gate">
      <form className="gate-card sheet" onSubmit={submit}>
        <p className="eyebrow">Ferrow Bank · Complaints</p>
        <h1>Complaints desk</h1>
        <p className="muted">
          File complaints, follow every case, and approve refunds over {eur(THRESHOLD)}.
        </p>
        <label htmlFor="key">Your personal API key</label>
        <input id="key" type="password" autoComplete="off" value={value} required
               onChange={(e) => setValue(e.target.value)} />
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn ink" disabled={busy || !value.trim()}>
          {busy ? "Checking…" : "Open the desk"}
        </button>
        <p className="fine">
          Your key decides your role: handlers file and follow cases, approvers also decide refunds
          over {eur(THRESHOLD)} (never their own filings), auditors read the case log. Kept for this tab
          only. Fictional bank, portfolio project.
        </p>
      </form>
    </main>
  );
}

/* ------------------------------------------------------------------ desk */

type View = "approvals" | "cases" | "new";

function Desk({ me, onSignOut }: { me: Me; onSignOut: () => void }) {
  const tabs: [View, string][] = ([["approvals", "Approvals"], ["cases", "Cases"], ["new", "New complaint"]] as [View, string][])
    .filter(([v]) => v === "cases" || can(me, "case:file"));
  const [view, setView] = useState<View>(
    can(me, "approval:decide") ? "approvals" : can(me, "case:file") ? "new" : "cases");
  const [focus, setFocus] = useState<string | null>(null); // a case to open in the log
  const [pending, setPending] = useState<number | null>(null);

  const authFail = useCallback((err: unknown) => {
    if (err instanceof ApiError && err.status === 401) onSignOut();
  }, [onSignOut]);

  return (
    <div className="desk">
      <header className="masthead">
        <div>
          <p className="eyebrow">Ferrow Bank · Complaints desk</p>
          <nav className="tabs" aria-label="Desk">
            {tabs.map(([v, name]) => (
              <button key={v} className={`tab ${view === v ? "on" : ""}`}
                      aria-current={view === v ? "page" : undefined} onClick={() => setView(v)}>
                {name}
                {v === "approvals" && pending ? <span className="badge">{pending}</span> : null}
              </button>
            ))}
          </nav>
        </div>
        <div className="masthead-meta">
          <span className="whoami">
            Signed in as <strong>{me.name}</strong> <span className={`role ${me.role}`}>{ROLE_LABEL[me.role] ?? me.role}</span>
          </span>
          <button className="btn ghost" onClick={onSignOut}>Sign out</button>
        </div>
      </header>

      {view === "approvals" && <Approvals me={me} onCount={setPending} onAuthFail={authFail} />}
      {view === "cases" && <CaseLog me={me} focus={focus} onAuthFail={authFail} />}
      {view === "new" && (
        <NewComplaint onAuthFail={authFail}
                      onFiled={(threadId) => { setFocus(threadId); setView("cases"); }} />
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ approvals */

function Approvals({ me, onCount, onAuthFail }: {
  me: Me; onCount: (n: number) => void; onAuthFail: (e: unknown) => void;
}) {
  const [queue, setQueue] = useState<QueueItem[] | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const q = await api.queue();
      setQueue(q);
      onCount(q.length);
      setError("");
      setSelected((cur) => (cur && q.some((i) => i.thread_id === cur) ? cur : q[0]?.thread_id ?? null));
    } catch (err) {
      onAuthFail(err);
      setError("Could not load the queue.");
    }
  }, [onCount, onAuthFail]);

  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, [load]);

  return (
    <>
      <nav className="rail" aria-label="Approval queue">
        <div className="rail-head">
          <span className="count" aria-live="polite">{queue ? `${queue.length} awaiting` : "…"}</span>
          <button className="btn ghost small" onClick={load}>Refresh</button>
        </div>
        <p className="rail-note">Refunds over {eur(THRESHOLD)} wait here for a second person.</p>
        {error && <p className="error" role="alert">{error}</p>}
        {queue?.length === 0 && <p className="empty">Nothing waiting. The desk is clear.</p>}
        <ol>
          {queue?.map((item, i) => (
            <li key={item.thread_id} style={{ animationDelay: `${i * 40}ms` }}>
              <button
                className={`ticket ${item.thread_id === selected ? "active" : ""}`}
                aria-current={item.thread_id === selected}
                onClick={() => setSelected(item.thread_id)}
              >
                <span className="ticket-id">{item.case_id}</span>
                <span className="ticket-amt">{eur(item.total_eur)}</span>
                <span className="ticket-meta">
                  {item.remedies.map((r) => label(r.kind)).join(" + ")} · {ago(item.requested_at)}
                </span>
              </button>
            </li>
          ))}
        </ol>
      </nav>
      <main className="workspace">
        {selected ? (
          <CaseSheet key={selected} me={me} threadId={selected} onDecided={load} />
        ) : (
          <p className="empty big">Select a case from the queue.</p>
        )}
      </main>
    </>
  );
}

/* ------------------------------------------------------------------ case log */

const FILTERS: (CaseStatus | "all")[] = ["all", "needs_approval", "completed", "escalated", "approved", "denied"];

function CaseLog({ me, focus, onAuthFail }: {
  me: Me; focus: string | null; onAuthFail: (e: unknown) => void;
}) {
  const [filter, setFilter] = useState<CaseStatus | "all">("all");
  const [runs, setRuns] = useState<CaseRun[] | null>(null);
  const [selected, setSelected] = useState<string | null>(focus);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await api.cases(filter);
      setRuns(r);
      setError("");
      setSelected((cur) => (cur && r.some((x) => x.thread_id === cur) ? cur : r[0]?.thread_id ?? null));
    } catch (err) {
      onAuthFail(err);
      setError("Could not load the case log.");
    }
  }, [filter, onAuthFail]);

  useEffect(() => { load(); }, [load]);

  const row = runs?.find((r) => r.thread_id === selected) ?? null;

  return (
    <>
      <nav className="rail" aria-label="Case log">
        <div className="rail-head">
          <span className="count">{runs ? `${runs.length} case${runs.length === 1 ? "" : "s"}` : "…"}</span>
          <button className="btn ghost small" onClick={load}>Refresh</button>
        </div>
        <div className="filters" role="group" aria-label="Filter by status">
          {FILTERS.map((f) => (
            <button key={f} className={`filter ${filter === f ? "on" : ""}`} aria-pressed={filter === f}
                    onClick={() => setFilter(f)}>
              {f === "all" ? "All" : STATUS_LABEL[f]}
            </button>
          ))}
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        {runs?.length === 0 && <p className="empty">No cases yet. File one under New complaint.</p>}
        <ol>
          {runs?.map((r, i) => (
            <li key={r.thread_id} style={{ animationDelay: `${Math.min(i, 12) * 30}ms` }}>
              <button className={`ticket status-${r.status} ${r.thread_id === selected ? "active" : ""}`}
                      aria-current={r.thread_id === selected} onClick={() => setSelected(r.thread_id)}>
                <span className="ticket-id">{r.case_id}</span>
                <span className="ticket-amt">{Number(r.paid_eur) > 0 ? eur(r.paid_eur) : "–"}</span>
                <span className="ticket-meta">
                  <span className={`dot ${r.status}`} aria-hidden /> {STATUS_LABEL[r.status]}
                  {r.source === "new" ? " · new" : ""} · {ago(r.created_at)}
                </span>
              </button>
            </li>
          ))}
        </ol>
      </nav>
      <main className="workspace">
        {selected ? (
          <CaseSheet key={selected + (row?.updated_at ?? "")} me={me} threadId={selected} run={row}
                     onDecided={load} />
        ) : (
          <p className="empty big">Select a case from the log.</p>
        )}
      </main>
    </>
  );
}

/* ------------------------------------------------------------------ new complaint */

function NewComplaint({ onFiled, onAuthFail }: {
  onFiled: (threadId: string) => void; onAuthFail: (e: unknown) => void;
}) {
  const [customers, setCustomers] = useState<Customer[] | null>(null);
  const [customer, setCustomer] = useState("");
  const [received, setReceived] = useState(today());
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");

  useEffect(() => {
    api.customers().then((c) => { setCustomers(c); setCustomer(c[0]?.customer_id ?? ""); })
      .catch((err) => { onAuthFail(err); setError("Could not load customers."); });
  }, [onAuthFail]);

  const current = customers?.find((c) => c.customer_id === customer);
  const shown = (customers ?? []).filter((c) =>
    !query || c.customer_id.includes(query) || c.products.some((p) => p.includes(query)));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await api.resolve(customer, text.trim(), received);
      onFiled(r.thread_id);
    } catch (err) {
      onAuthFail(err);
      setError(err instanceof ApiError ? `The agent could not process it: ${err.message}` : "The service could not be reached.");
      setBusy(false);
    }
  }

  return (
    <>
      <nav className="rail" aria-label="Customers">
        <div className="rail-head"><span className="count">{customers ? `${customers.length} customers` : "…"}</span></div>
        <label className="search">
          <span className="sr-only">Search customers</span>
          <input placeholder="Search id or product" value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
        <ol>
          {shown.map((c) => (
            <li key={c.customer_id}>
              <button className={`ticket plain ${c.customer_id === customer ? "active" : ""}`}
                      aria-current={c.customer_id === customer}
                      onClick={() => setCustomer(c.customer_id)}>
                <span className="ticket-id">{c.customer_id.replace(/^cus-/, "")}</span>
                <span className="ticket-meta">{c.products.map(label).join(" · ") || "no accounts"}</span>
              </button>
            </li>
          ))}
        </ol>
      </nav>
      <main className="workspace">
        <form className="sheet case intake" onSubmit={submit} aria-busy={busy}>
          <p className="eyebrow">New complaint · synthetic customers only</p>
          <h2>File a complaint for {current ? <span className="fig">{current.customer_id}</span> : "a customer"}</h2>
          <p className="muted">
            The agent triages it, checks the customer's transactions, finds the governing policy, proposes a
            remedy and drafts a reply. Refunds over {eur(THRESHOLD)} go to Approvals; nothing is sent to the customer.
          </p>

          <div className="intake-row">
            <label>
              Received
              <input type="date" value={received} max={today()} onChange={(e) => setReceived(e.target.value)} required />
            </label>
            <div className="accounts">
              <span className="label-like">Accounts</span>
              <ul className="chips">{(current?.products ?? []).map((p) => <li key={p}>{label(p)}</li>)}</ul>
            </div>
          </div>

          <label htmlFor="complaint">
            Complaint, in the customer's words
            {current?.example_complaint && (
              <button type="button" className="link" onClick={() => setText(current.example_complaint ?? "")}>
                Use this customer's example
              </button>
            )}
          </label>
          <textarea id="complaint" value={text} onChange={(e) => setText(e.target.value)} rows={8}
                    maxLength={8000} required minLength={20}
                    placeholder="e.g. I was charged twice for the same €201 purchase on my card last week." />
          <p className="fine">Emails, phone numbers, URLs and long numbers are removed before any model sees the text.</p>

          {error && <p className="error" role="alert">{error}</p>}
          <div className="intake-actions">
            <button className="btn approve" disabled={busy || !customer || text.trim().length < 20}>
              {busy ? "The agent is working…" : "Resolve complaint"}
            </button>
            {busy && (
              <ol className="steps" aria-live="polite">
                {["Triage", "Investigate", "Decide", "Policy gate", "Draft reply"].map((s, i) => (
                  <li key={s} style={{ animationDelay: `${i * 2.4}s` }}>{s}</li>
                ))}
                <li className="muted">usually 10–15 s</li>
              </ol>
            )}
          </div>
        </form>
      </main>
    </>
  );
}

/* ------------------------------------------------------------------ case sheet */

function CaseSheet({ me, threadId, run, onDecided }: {
  me: Me; threadId: string; run?: CaseRun | null; onDecided: () => void;
}) {
  const [c, setC] = useState<CaseDetail | null>(null);
  const [error, setError] = useState("");
  const [stamp, setStamp] = useState<Decision | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    api.detail(threadId).then(setC).catch(() => setError("Could not load this case."));
  }, [threadId]);

  useEffect(() => { if (c) heading.current?.focus(); }, [c]);

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!c) return <p className="muted loading">Loading case…</p>;

  const total = c.remedies
    .filter((r) => r.kind === "refund" || r.kind === "fee_reversal")
    .reduce((s, r) => s + Number(r.amount_eur), 0);
  const paid = (c.executed ?? []).reduce((s, e) => s + Number(e.amount_eur), 0);
  const awaiting = c.paused && c.approval_status === "pending";
  const ownFiling = Boolean(c.filed_by) && c.filed_by === me.user_id;
  const mayDecide = awaiting && can(me, "approval:decide") && !ownFiling;

  return (
    <article className="sheet case" aria-labelledby="case-title">
      {stamp && <div className={`stamp ${stamp}`} aria-hidden>{stamp}</div>}

      <header className="case-head">
        <div>
          <p className="eyebrow">
            Case {c.case_id} · customer {c.customer_id ?? "–"} · received {c.received_date}
          </p>
          <h2 id="case-title" tabIndex={-1} ref={heading}>
            {c.triage.summary ?? "Complaint"}
          </h2>
          <ul className="chips" aria-label="Triage">
            <li>{label(c.triage.product)}</li>
            <li>{label(c.triage.issue)}</li>
            {(c.triage.flags ?? []).map((f) => <li key={f} className="flag">{label(f)}</li>)}
            <li className="deadline">
              Reply due {c.deadline.due_date} · {label(c.deadline.type)}
            </li>
          </ul>
        </div>
        <Amount total={total} paid={awaiting ? null : paid} />
      </header>

      {run && (
        <section className={`outcome status-${run.status}`} aria-label="Outcome">
          <span className={`dot ${run.status}`} aria-hidden />
          <strong>{STATUS_LABEL[run.status]}</strong>
          {run.filed_by_name && <span>· filed by {run.filed_by_name}</span>}
          {run.outcome && <span>· reply outcome: {label(run.outcome)}</span>}
          {run.approver && (
            <span>· {run.status === "denied" ? "denied" : "approved"} by {run.approver}
              {run.decision_note ? ` (“${run.decision_note}”)` : ""}</span>
          )}
          {c.gate?.reasons?.length ? <span className="muted">· {c.gate.reasons.join("; ")}</span> : null}
          {run.seconds && <span className="muted">· {Number(run.seconds).toFixed(1)} s</span>}
        </section>
      )}

      <section className="grid">
        <div>
          <h3>Proposed remedy</h3>
          <ul className="remedies">
            {c.remedies.map((r, i) => (
              <li key={i}>
                <span className="remedy-kind">{label(r.kind)}</span>
                {Number(r.amount_eur) > 0 && <span className="fig">{eur(r.amount_eur)}</span>}
                <p>{r.reason}</p>
              </li>
            ))}
          </ul>
          {c.rationale && <p className="rationale"><strong>Rationale.</strong> {c.rationale}</p>}

          <h3>Complaint</h3>
          <blockquote className="narrative">{c.narrative}</blockquote>

          {c.draft?.reply && (
            <>
              <h3>Draft reply <span className="muted">(for the handler to check and send)</span></h3>
              <div className="reply">{c.draft.reply}</div>
              {c.draft.citations?.length ? (
                <p className="cites">Cites {c.draft.citations.map((x) => <span key={x} className="cite">{x}</span>)}</p>
              ) : null}
            </>
          )}
        </div>

        <div>
          <h3>Account evidence <span className="muted">({c.evidence.rows.length} rows)</span></h3>
          <EvidenceTable rows={c.evidence.rows} />
          {c.evidence.sql && (
            <details className="sql">
              <summary>Query the agent ran (read-only)</summary>
              <pre>{c.evidence.sql}</pre>
            </details>
          )}

          <h3>Policies retrieved</h3>
          <ul className="policies">
            {c.policies.map((p) => (
              <li key={p.citation}>
                <details>
                  <summary><span className="cite">{p.citation}</span> {p.title}</summary>
                  <p>{p.text}</p>
                </details>
              </li>
            ))}
          </ul>
        </div>
      </section>

      {mayDecide && (
        <DecisionForm
          me={me}
          threadId={threadId}
          onDone={(d) => { setStamp(d); setTimeout(onDecided, 1400); }}
        />
      )}
      {awaiting && !mayDecide && (
        <footer className="decision readonly">
          <p className="status">
            {ownFiling
              ? "You filed this case, so a second approver must decide it (FP-RM-01 §2)."
              : "Awaiting a decision by an approver. Your role can view it but not decide."}
          </p>
        </footer>
      )}
    </article>
  );
}

function Amount({ total, paid }: { total: number; paid: number | null }) {
  // A ruler from €0 to twice the threshold, so "how far over the limit" is visible at a glance.
  const max = Math.max(THRESHOLD * 2, total * 1.1);
  const pct = Math.min(100, (total / max) * 100);
  const limit = (THRESHOLD / max) * 100;
  const over = total > THRESHOLD;
  return (
    <div className="amount" aria-label={`Proposed ${eur(total)}, threshold ${eur(THRESHOLD)}`}>
      <span className="amount-label">{paid === null ? "Total to pay" : "Proposed"}</span>
      <span className="amount-fig">{eur(total)}</span>
      <div className="rule" aria-hidden>
        <div className={`rule-fill ${over ? "" : "within"}`} style={{ width: `${pct}%` }} />
        <div className="rule-limit" style={{ left: `${limit}%` }}><span>{eur(THRESHOLD)}</span></div>
      </div>
      <span className="amount-over">
        {over ? `${eur(total - THRESHOLD)} over the approval limit` : "Within the limit: no approval needed"}
      </span>
      {paid !== null && <span className="amount-paid">Paid <span className="fig">{eur(paid)}</span></span>}
    </div>
  );
}

function EvidenceTable({ rows }: { rows: Record<string, unknown>[] }) {
  if (!rows.length) return <p className="muted">No records returned.</p>;
  const preferred = ["txn_id", "ts", "type", "merchant", "amount_eur", "direction", "status", "reference"];
  const cols = preferred.filter((k) => k in rows[0]).concat(
    Object.keys(rows[0]).filter((k) => !preferred.includes(k)).slice(0, 2));
  return (
    <div className="table-wrap" tabIndex={0} aria-label="Account evidence">
      <table>
        <thead><tr>{cols.map((k) => <th key={k} scope="col">{label(k)}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {cols.map((k) => {
                const v = r[k];
                const s = v === null || v === undefined ? "–" : String(v);
                const isNum = k.includes("amount");
                return (
                  <td key={k} className={isNum ? "fig" : ""}>
                    {k === "ts" ? s.slice(0, 10) : isNum ? eur(s) : s}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function DecisionForm({ me, threadId, onDone }: {
  me: Me; threadId: string; onDone: (d: Decision) => void;
}) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<Decision | null>(null);
  const [msg, setMsg] = useState("");

  async function decide(d: Decision) {
    if (d === "denied" && !note.trim()) { setMsg("A denial needs a note explaining why."); return; }
    setBusy(d);
    setMsg("");
    try {
      await api.decide(threadId, d, note.trim());
      setMsg(d === "approved" ? "Approved. The case resumed and the reply is drafted."
                              : "Denied. The case resumed with your note.");
      onDone(d);
    } catch (err) {
      setMsg(err instanceof ApiError && err.status === 409
        ? "This case was already decided by someone else."
        : err instanceof ApiError && err.status === 403
          ? err.message
          : "The decision could not be recorded. Try again.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <footer className="decision">
      <div className="fields">
        <p className="as">Recorded as <strong>{me.name}</strong></p>
        <label className="grow">
          Note <span className="muted">(required to deny)</span>
          <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000} />
        </label>
      </div>
      <div className="actions">
        <button className="btn deny" disabled={busy !== null} onClick={() => decide("denied")}>
          {busy === "denied" ? "Recording…" : "Deny"}
        </button>
        <button className="btn approve" disabled={busy !== null} onClick={() => decide("approved")}>
          {busy === "approved" ? "Recording…" : "Approve payment"}
        </button>
      </div>
      <p className="status" role="status" aria-live="polite">{msg}</p>
    </footer>
  );
}
