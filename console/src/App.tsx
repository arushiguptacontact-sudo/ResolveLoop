import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  CaseDetail,
  Decision,
  QueueItem,
  THRESHOLD,
  ago,
  api,
  clearKey,
  eur,
  getKey,
  label,
  setKey,
} from "./api";

export default function App() {
  const [hasKey, setHasKey] = useState(Boolean(getKey()));
  if (!hasKey) return <KeyGate onReady={() => setHasKey(true)} />;
  return <Desk onSignOut={() => { clearKey(); setHasKey(false); }} />;
}

/* ------------------------------------------------------------------ key entry */

function KeyGate({ onReady }: { onReady: () => void }) {
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setKey(value.trim());
    try {
      await api.queue();
      onReady();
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
        <h1>Refund approvals</h1>
        <p className="muted">
          Refunds over {eur(THRESHOLD)} wait here for a second person (policy FP-RM-01).
        </p>
        <label htmlFor="key">API key</label>
        <input id="key" type="password" autoComplete="off" value={value} required
               onChange={(e) => setValue(e.target.value)} />
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn ink" disabled={busy || !value.trim()}>
          {busy ? "Checking…" : "Open the desk"}
        </button>
        <p className="fine">Kept for this tab only. Fictional bank, portfolio project.</p>
      </form>
    </main>
  );
}

/* ------------------------------------------------------------------ desk */

function Desk({ onSignOut }: { onSignOut: () => void }) {
  const [queue, setQueue] = useState<QueueItem[] | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const q = await api.queue();
      setQueue(q);
      setError("");
      setSelected((cur) => (cur && q.some((i) => i.thread_id === cur) ? cur : q[0]?.thread_id ?? null));
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) onSignOut();
      else setError("Could not load the queue.");
    }
  }, [onSignOut]);

  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, [load]);

  return (
    <div className="desk">
      <header className="masthead">
        <div>
          <p className="eyebrow">Ferrow Bank · Complaints</p>
          <h1>Refund approvals</h1>
        </div>
        <div className="masthead-meta">
          <span className="count" aria-live="polite">
            {queue ? `${queue.length} awaiting` : "…"}
          </span>
          <button className="btn ghost" onClick={load}>Refresh</button>
          <button className="btn ghost" onClick={onSignOut}>Sign out</button>
        </div>
      </header>

      <nav className="rail" aria-label="Approval queue">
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
          <CaseSheet key={selected} threadId={selected} onDecided={load} />
        ) : (
          <p className="empty big">Select a case from the queue.</p>
        )}
      </main>
    </div>
  );
}

/* ------------------------------------------------------------------ case sheet */

function CaseSheet({ threadId, onDecided }: { threadId: string; onDecided: () => void }) {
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

  return (
    <article className="sheet case" aria-labelledby="case-title">
      {stamp && <div className={`stamp ${stamp}`} aria-hidden>{stamp}</div>}

      <header className="case-head">
        <div>
          <p className="eyebrow">Case {c.case_id} · received {c.received_date}</p>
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
        <Amount total={total} />
      </header>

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

      <DecisionForm
        threadId={threadId}
        disabled={!c.paused || c.approval_status !== "pending"}
        onDone={(d) => { setStamp(d); setTimeout(onDecided, 1400); }}
      />
    </article>
  );
}

function Amount({ total }: { total: number }) {
  // A ruler from €0 to twice the threshold, so "how far over the limit" is visible at a glance.
  const max = Math.max(THRESHOLD * 2, total * 1.1);
  const pct = Math.min(100, (total / max) * 100);
  const limit = (THRESHOLD / max) * 100;
  return (
    <div className="amount" aria-label={`Total ${eur(total)}, threshold ${eur(THRESHOLD)}`}>
      <span className="amount-label">Total to pay</span>
      <span className="amount-fig">{eur(total)}</span>
      <div className="rule" aria-hidden>
        <div className="rule-fill" style={{ width: `${pct}%` }} />
        <div className="rule-limit" style={{ left: `${limit}%` }}><span>{eur(THRESHOLD)}</span></div>
      </div>
      <span className="amount-over">{eur(total - THRESHOLD)} over the approval limit</span>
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

function DecisionForm({ threadId, disabled, onDone }: {
  threadId: string; disabled: boolean; onDone: (d: Decision) => void;
}) {
  const [approver, setApprover] = useState(localStorage.getItem("resolveloop.approver") ?? "");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<Decision | null>(null);
  const [msg, setMsg] = useState("");

  async function decide(d: Decision) {
    if (!approver.trim()) { setMsg("Enter your name to record the decision."); return; }
    if (d === "denied" && !note.trim()) { setMsg("A denial needs a note explaining why."); return; }
    setBusy(d);
    setMsg("");
    try {
      localStorage.setItem("resolveloop.approver", approver.trim());
      await api.decide(threadId, d, approver.trim(), note.trim());
      setMsg(d === "approved" ? "Approved. The case resumed and the reply is drafted."
                              : "Denied. The case resumed with your note.");
      onDone(d);
    } catch (err) {
      setMsg(err instanceof ApiError && err.status === 409
        ? "This case was already decided by someone else."
        : "The decision could not be recorded. Try again.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <footer className="decision">
      <div className="fields">
        <label>
          Approver
          <input value={approver} onChange={(e) => setApprover(e.target.value)}
                 autoComplete="name" disabled={disabled} />
        </label>
        <label className="grow">
          Note <span className="muted">(required to deny)</span>
          <input value={note} onChange={(e) => setNote(e.target.value)} maxLength={1000}
                 disabled={disabled} />
        </label>
      </div>
      <div className="actions">
        <button className="btn deny" disabled={disabled || busy !== null}
                onClick={() => decide("denied")}>
          {busy === "denied" ? "Recording…" : "Deny"}
        </button>
        <button className="btn approve" disabled={disabled || busy !== null}
                onClick={() => decide("approved")}>
          {busy === "approved" ? "Recording…" : "Approve payment"}
        </button>
      </div>
      <p className="status" role="status" aria-live="polite">
        {disabled && !msg ? "This case is no longer awaiting a decision." : msg}
      </p>
    </footer>
  );
}
