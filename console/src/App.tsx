import { FormEvent, KeyboardEvent as ReactKeyboardEvent, useCallback, useEffect, useRef, useState } from "react";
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
  daysUntil,
  dueLevel,
  dueText,
  eur,
  fmtDate,
  getKey,
  getMe,
  label,
  setKey,
  setMe,
  today,
} from "./api";

export default function App() {
  const [me, setMeState] = useState<Me | null>(getKey() ? getMe() : null);
  const [notice, setNotice] = useState("");
  if (!me) {
    return <KeyGate notice={notice} onReady={(m) => { setMe(m); setMeState(m); setNotice(""); }} />;
  }
  return (
    <Desk me={me} onSignOut={(why) => { clearKey(); setNotice(why ?? ""); setMeState(null); }} />
  );
}

/* ------------------------------------------------------------------ shared bits */

const ROLE_CAN: Record<string, string> = {
  handler: "File complaints and follow every case.",
  approver: `Everything a handler does, plus approve or deny refunds over ${eur(THRESHOLD)}, never on cases you filed.`,
  auditor: "Read the case log and every decision. Nothing can be changed.",
  operator: "Break-glass operator key: file and read cases. Cannot approve refunds.",
};

const STEPS = ["Reads the complaint", "Checks transactions", "Finds the policy", "Proposes a remedy", "Drafts the reply"];

/** j / k or arrow keys move through a list, unless the user is typing. */
function useListKeys(ids: string[], selected: string | null, select: (id: string) => void) {
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const t = e.target as HTMLElement;
      if (e.metaKey || e.ctrlKey || e.altKey || /INPUT|TEXTAREA|SELECT/.test(t.tagName)) return;
      const step = e.key === "j" || e.key === "ArrowDown" ? 1 : e.key === "k" || e.key === "ArrowUp" ? -1 : 0;
      if (!step || !ids.length) return;
      e.preventDefault();
      const i = selected ? ids.indexOf(selected) : -1;
      const next = ids[Math.max(0, Math.min(ids.length - 1, i + step))];
      select(next);
      document.querySelector(`[data-id="${CSS.escape(next)}"]`)?.scrollIntoView({ block: "nearest" });
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [ids, selected, select]);
}

function Due({ date, type, open }: { date?: string | null; type?: string | null; open: boolean }) {
  // Urgency only matters while the case is still open; a resolved case just shows its date.
  const days = open ? daysUntil(date) : null;
  return (
    <span className={`due ${dueLevel(days)}`}>
      Reply due {fmtDate(date)}{days !== null && <strong> · {dueText(days)}</strong>}
      {type ? <span className="muted"> ({label(type)})</span> : null}
    </span>
  );
}

/* ------------------------------------------------------------------ sign in */

function KeyGate({ notice, onReady }: { notice: string; onReady: (me: Me) => void }) {
  const [value, setValue] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [show, setShow] = useState(false);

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
        ? "That key wasn't recognised. Check for missing characters and try again."
        : "The service couldn't be reached. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="gate">
      <form className="gate-card sheet" onSubmit={submit}>
        <p className="eyebrow">Ferrow Bank · Complaints</p>
        <h1>Complaints desk</h1>
        <p className="lede">
          An AI agent drafts the resolution for each complaint. People check it, and any refund
          over {eur(THRESHOLD)} needs a second person's approval.
        </p>
        {notice && <p className="notice" role="status">{notice}</p>}

        <label htmlFor="key">Your personal access key</label>
        <div className="key-field">
          <input id="key" type={show ? "text" : "password"} autoComplete="off" spellCheck={false}
                 value={value} required autoFocus placeholder="Paste your key"
                 onChange={(e) => setValue(e.target.value)} />
          <button type="button" className="reveal" onClick={() => setShow((s) => !s)}
                  aria-pressed={show} aria-controls="key">
            {show ? "Hide" : "Show"}
          </button>
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="btn ink" disabled={busy || !value.trim()}>
          {busy ? "Checking your key…" : "Sign in"}
        </button>

        <h3>Your key decides what you can do</h3>
        <ul className="rolecards">
          {(["handler", "approver", "auditor"] as const).map((r) => (
            <li key={r}><span className={`role ${r}`}>{ROLE_LABEL[r]}</span> {ROLE_CAN[r]}</li>
          ))}
        </ul>
        <p className="fine">
          No key? This is a portfolio demo with a fictional bank and synthetic customers; ask the
          project owner for one. Your key is kept for this browser tab only.
        </p>
      </form>
    </main>
  );
}

/* ------------------------------------------------------------------ desk */

type View = "approvals" | "cases" | "new";
const VIEW_NAME: Record<View, string> = { approvals: "Approvals", cases: "Case log", new: "New complaint" };

function Desk({ me, onSignOut }: { me: Me; onSignOut: (why?: string) => void }) {
  const tabs = (["approvals", "cases", "new"] as View[]).filter((v) => v === "cases" || can(me, "case:file"));
  const [view, setView] = useState<View>(
    can(me, "approval:decide") ? "approvals" : can(me, "case:file") ? "new" : "cases");
  const [filed, setFiled] = useState<string | null>(null); // a case just filed, to open in the log
  const [pending, setPending] = useState<number | null>(null);
  const [help, setHelp] = useState(false);

  useEffect(() => { document.title = `${VIEW_NAME[view]} · Ferrow complaints desk`; }, [view]);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const t = e.target as HTMLElement;
      if (/INPUT|TEXTAREA/.test(t.tagName)) return;
      if (e.key === "?") setHelp((h) => !h);
      if (e.key === "Escape") setHelp(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const authFail = useCallback((err: unknown) => {
    if (err instanceof ApiError && err.status === 401) onSignOut("Your session ended. Please sign in again.");
  }, [onSignOut]);

  const go = (v: View) => { setFiled(null); setView(v); };

  return (
    <div className="desk">
      <header className="masthead">
        <div>
          <p className="eyebrow">Ferrow Bank · Complaints desk</p>
          <nav className="tabs" aria-label="Desk">
            {tabs.map((v) => (
              <button key={v} className={`tab ${view === v ? "on" : ""}`}
                      aria-current={view === v ? "page" : undefined} onClick={() => go(v)}>
                {VIEW_NAME[v]}
                {v === "approvals" && pending ? (
                  <span className="badge" aria-label={`${pending} waiting`}>{pending}</span>
                ) : null}
              </button>
            ))}
          </nav>
        </div>
        <div className="masthead-meta">
          <button className="btn ghost small" onClick={() => setHelp(true)} aria-haspopup="dialog">
            How it works
          </button>
          <span className="whoami">
            <strong>{me.name}</strong> <span className={`role ${me.role}`}>{ROLE_LABEL[me.role] ?? me.role}</span>
          </span>
          <button className="btn ghost small" onClick={() => onSignOut()}>Sign out</button>
        </div>
      </header>

      <Welcome me={me} onHelp={() => setHelp(true)} />

      {view === "approvals" && (
        <Approvals me={me} onCount={setPending} onAuthFail={authFail}
                   onNew={can(me, "case:file") ? () => go("new") : undefined} />
      )}
      {view === "cases" && <CaseLog me={me} filed={filed} onAuthFail={authFail} />}
      {view === "new" && (
        <NewComplaint onAuthFail={authFail} onFiled={(id) => { setFiled(id); setView("cases"); }} />
      )}

      {help && <Guide me={me} onClose={() => setHelp(false)} />}
    </div>
  );
}

function Welcome({ me, onHelp }: { me: Me; onHelp: () => void }) {
  const key = `resolveloop.welcomed.${me.user_id}`;
  const [open, setOpen] = useState(() => !localStorage.getItem(key));
  if (!open) return null;
  const close = () => { localStorage.setItem(key, "1"); setOpen(false); };
  const first = me.name.split(" ")[0];
  return (
    <aside className="welcome" aria-label="Welcome">
      <p>
        <strong>Welcome, {first}.</strong> You're signed in as{" "}
        {/^[aeiou]/i.test(me.role) ? "an" : "a"} {ROLE_LABEL[me.role]?.toLowerCase() ?? me.role}.{" "}
        {ROLE_CAN[me.role] ?? ""}
        {" "}<button className="link" onClick={onHelp}>See how the desk works</button>
      </p>
      <button className="btn ghost small" onClick={close}>Got it</button>
    </aside>
  );
}

function Guide({ me, onClose }: { me: Me; onClose: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => { ref.current?.focus(); }, []);
  return (
    <div className="scrim" onClick={onClose}>
      <div className="guide sheet" role="dialog" aria-modal="true" aria-labelledby="guide-title"
           tabIndex={-1} ref={ref} onClick={(e) => e.stopPropagation()}>
        <header>
          <h2 id="guide-title">How the complaints desk works</h2>
          <button className="btn ghost small" onClick={onClose} aria-label="Close">Close</button>
        </header>
        <ol className="flow">
          <li><strong>A complaint is filed.</strong> A handler pastes it in under <em>New complaint</em>.</li>
          <li><strong>The agent does the legwork.</strong> It works out the product and issue, checks the
            customer's transactions (read-only), finds the policy that applies and proposes a remedy.</li>
          <li><strong>The €{THRESHOLD} rule.</strong> Any refund over {eur(THRESHOLD)} stops and waits
            in <em>Approvals</em>. A second person must approve it, never the person who filed it.</li>
          <li><strong>A reply is drafted.</strong> With policy citations, for a handler to check and send.
            Nothing goes to the customer automatically.</li>
          <li><strong>Everything is logged.</strong> The <em>Case log</em> shows each case's outcome, who
            filed it and who approved it.</li>
        </ol>
        <h3>You are signed in as {ROLE_LABEL[me.role] ?? me.role}</h3>
        <p>{ROLE_CAN[me.role]}</p>
        <h3>Shortcuts</h3>
        <ul className="keys">
          <li><kbd>j</kbd> / <kbd>k</kbd> or <kbd>↓</kbd> / <kbd>↑</kbd> move through the list</li>
          <li><kbd>⌘</kbd> <kbd>Enter</kbd> files a complaint from the form</li>
          <li><kbd>?</kbd> opens this guide, <kbd>Esc</kbd> closes it</li>
        </ul>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ approvals */

function Approvals({ me, onCount, onAuthFail, onNew }: {
  me: Me; onCount: (n: number) => void; onAuthFail: (e: unknown) => void; onNew?: () => void;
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
      setError("The queue couldn't be loaded. It will retry automatically.");
    }
  }, [onCount, onAuthFail]);

  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, [load]);

  useListKeys((queue ?? []).map((q) => q.thread_id), selected, setSelected);

  return (
    <>
      <nav className="rail" aria-label="Approval queue">
        <div className="rail-head">
          <span className="count" aria-live="polite">
            {queue ? `${queue.length} waiting for approval` : "Loading…"}
          </span>
          <button className="btn ghost small" onClick={load} title="Refreshes every 20 seconds">Refresh</button>
        </div>
        <p className="rail-note">
          Refunds over {eur(THRESHOLD)} wait here until a second person approves or denies them.
        </p>
        {error && <p className="error" role="alert">{error}</p>}
        {!queue && !error && <Skeleton />}
        {queue?.length === 0 && (
          <div className="empty-card">
            <p><strong>Nothing waiting.</strong> The desk is clear.</p>
            {onNew && (
              <p className="muted">
                To see the approval step, file a complaint with a refund over {eur(THRESHOLD)}.{" "}
                <button className="link" onClick={onNew}>File a complaint</button>
              </p>
            )}
          </div>
        )}
        <ol>
          {queue?.map((item, i) => (
            <li key={item.thread_id} style={{ animationDelay: `${i * 40}ms` }}>
              <button data-id={item.thread_id}
                      className={`ticket ${item.thread_id === selected ? "active" : ""}`}
                      aria-current={item.thread_id === selected}
                      onClick={() => setSelected(item.thread_id)}>
                <span className="ticket-id">{item.case_id}</span>
                <span className="ticket-amt">{eur(item.total_eur)}</span>
                <span className="ticket-sub">
                  {item.remedies.map((r) => label(r.kind)).join(" + ") || "Remedy"}
                </span>
                <span className="ticket-meta">waiting {ago(item.requested_at).replace(" ago", "")}</span>
              </button>
            </li>
          ))}
        </ol>
        {queue && queue.length > 1 && <p className="hint"><kbd>j</kbd> <kbd>k</kbd> to move</p>}
      </nav>
      <main className="workspace">
        {selected ? (
          <CaseSheet key={selected} me={me} threadId={selected} onDecided={load} />
        ) : queue?.length === 0 ? (
          <p className="empty big">No refunds are waiting for approval.</p>
        ) : (
          <p className="empty big">Choose a case from the queue.</p>
        )}
      </main>
    </>
  );
}

function Skeleton() {
  return (
    <ol aria-hidden>
      {[0, 1, 2].map((i) => <li key={i}><div className="ticket skeleton" /></li>)}
    </ol>
  );
}

/* ------------------------------------------------------------------ case log */

const FILTERS: (CaseStatus | "all")[] = ["all", "needs_approval", "completed", "escalated", "approved", "denied"];
const FILTER_NAME: Record<CaseStatus | "all", string> = {
  all: "All", needs_approval: "Awaiting approval", completed: "Completed", escalated: "Escalated",
  approved: "Approved", denied: "Denied",
};

function CaseLog({ me, filed, onAuthFail }: {
  me: Me; filed: string | null; onAuthFail: (e: unknown) => void;
}) {
  const [filter, setFilter] = useState<CaseStatus | "all">("all");
  const [query, setQuery] = useState("");
  const [runs, setRuns] = useState<CaseRun[] | null>(null);
  const [selected, setSelected] = useState<string | null>(filed);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await api.cases("all");
      setRuns(r);
      setError("");
      setSelected((cur) => (cur && r.some((x) => x.thread_id === cur) ? cur : r[0]?.thread_id ?? null));
    } catch (err) {
      onAuthFail(err);
      setError("The case log couldn't be loaded.");
    }
  }, [onAuthFail]);

  useEffect(() => { load(); }, [load]);

  const q = query.trim().toLowerCase();
  const shown = (runs ?? []).filter((r) =>
    (filter === "all" || r.status === filter) &&
    (!q || [r.case_id, r.customer_id, r.product, r.issue, r.filed_by_name, r.approver]
      .some((v) => (v ?? "").toLowerCase().replace(/_/g, " ").includes(q))));
  const counts = (runs ?? []).reduce<Record<string, number>>((m, r) => {
    m[r.status] = (m[r.status] ?? 0) + 1;
    return m;
  }, {});

  useListKeys(shown.map((r) => r.thread_id), selected, setSelected);

  const row = runs?.find((r) => r.thread_id === selected) ?? null;

  return (
    <>
      <nav className="rail" aria-label="Case log">
        <div className="rail-head">
          <span className="count">{runs ? `${shown.length} of ${runs.length} cases` : "Loading…"}</span>
          <button className="btn ghost small" onClick={load}>Refresh</button>
        </div>
        <label className="search">
          <span className="sr-only">Search cases</span>
          <input type="search" placeholder="Search case, customer, product, person"
                 value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
        <div className="filters" role="group" aria-label="Filter by status">
          {FILTERS.map((f) => {
            const n = f === "all" ? runs?.length ?? 0 : counts[f] ?? 0;
            return (
              <button key={f} className={`filter ${filter === f ? "on" : ""}`} aria-pressed={filter === f}
                      onClick={() => setFilter(f)} disabled={f !== "all" && n === 0 && filter !== f}>
                {f !== "all" && <span className={`dot ${f}`} aria-hidden />} {FILTER_NAME[f]}
                <span className="n">{n}</span>
              </button>
            );
          })}
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        {!runs && !error && <Skeleton />}
        {runs?.length === 0 && <p className="empty">No cases yet. File one under New complaint.</p>}
        {runs && runs.length > 0 && shown.length === 0 && (
          <p className="empty">
            No cases match.{" "}
            <button className="link" onClick={() => { setQuery(""); setFilter("all"); }}>Clear filters</button>
          </p>
        )}
        <ol>
          {shown.map((r, i) => (
            <li key={r.thread_id} style={{ animationDelay: `${Math.min(i, 12) * 30}ms` }}>
              <button data-id={r.thread_id}
                      className={`ticket status-${r.status} ${r.thread_id === selected ? "active" : ""}`}
                      aria-current={r.thread_id === selected} onClick={() => setSelected(r.thread_id)}>
                <span className="ticket-id">
                  {r.case_id}{r.thread_id === filed && <span className="new-tag">just filed</span>}
                </span>
                <span className="ticket-amt">{Number(r.paid_eur) > 0 ? eur(r.paid_eur) : ""}</span>
                <span className="ticket-sub">
                  {[label(r.product), label(r.issue)].filter(Boolean).join(" · ") || "Complaint"}
                </span>
                <span className="ticket-meta">
                  <span className={`dot ${r.status}`} aria-hidden /> {STATUS_LABEL[r.status]} · {ago(r.created_at)}
                </span>
              </button>
            </li>
          ))}
        </ol>
      </nav>
      <main className="workspace">
        {selected ? (
          <CaseSheet key={selected + (row?.updated_at ?? "")} me={me} threadId={selected} run={row}
                     justFiled={selected === filed} onDecided={load} />
        ) : runs?.length ? (
          <p className="empty big">Choose a case from the log.</p>
        ) : null}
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
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const form = useRef<HTMLFormElement>(null);

  useEffect(() => {
    api.customers().then((c) => { setCustomers(c); setCustomer(c[0]?.customer_id ?? ""); })
      .catch((err) => { onAuthFail(err); setError("The customer list couldn't be loaded."); });
  }, [onAuthFail]);

  useEffect(() => {
    if (!busy) return;
    const start = Date.now();
    const t = setInterval(() => setElapsed((Date.now() - start) / 1000), 250);
    return () => clearInterval(t);
  }, [busy]);

  const current = customers?.find((c) => c.customer_id === customer);
  const q = query.trim().toLowerCase();
  const shown = (customers ?? []).filter((c) =>
    !q || c.customer_id.includes(q) || c.products.some((p) => label(p).includes(q))
    || (c.example_complaint ?? "").toLowerCase().includes(q));
  const ids = shown.map((c) => c.customer_id);
  useListKeys(ids, customer, (id) => { if (!busy) setCustomer(id); });

  const chars = text.trim().length;
  const ready = !busy && Boolean(customer) && chars >= 20;

  async function submit(e?: FormEvent) {
    e?.preventDefault();
    if (!ready) return;
    setBusy(true);
    setElapsed(0);
    setError("");
    try {
      const r = await api.resolve(customer, text.trim(), received);
      onFiled(r.thread_id);
    } catch (err) {
      onAuthFail(err);
      setError(err instanceof ApiError
        ? `The agent couldn't process this complaint (${err.message}). Your text is still here; try again.`
        : "The service couldn't be reached. Your text is still here; try again.");
      setBusy(false);
    }
  }

  function onKeyDown(e: ReactKeyboardEvent) {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); submit(); }
  }

  const step = Math.min(STEPS.length - 1, Math.floor(elapsed / 2.6));

  return (
    <>
      <nav className="rail" aria-label="Customers">
        <div className="rail-head">
          <span className="count">{customers ? `Step 1 · choose a customer` : "Loading…"}</span>
        </div>
        <label className="search">
          <span className="sr-only">Search customers</span>
          <input type="search" placeholder="Search id, product or complaint text" value={query}
                 onChange={(e) => setQuery(e.target.value)} />
        </label>
        {!customers && !error && <Skeleton />}
        {customers && shown.length === 0 && <p className="empty">No customers match.</p>}
        <ol>
          {shown.map((c) => (
            <li key={c.customer_id}>
              <button data-id={c.customer_id} disabled={busy}
                      className={`ticket plain ${c.customer_id === customer ? "active" : ""}`}
                      aria-current={c.customer_id === customer}
                      onClick={() => setCustomer(c.customer_id)}>
                <span className="ticket-id">{c.customer_id.replace(/^cus-/, "")}</span>
                <span className="ticket-amt" />
                <span className="ticket-sub">{c.products.map(label).join(" · ") || "No accounts"}</span>
                {c.example_complaint && (
                  <span className="ticket-meta snippet">“{c.example_complaint.slice(0, 90)}…”</span>
                )}
              </button>
            </li>
          ))}
        </ol>
      </nav>
      <main className="workspace">
        <form ref={form} className="sheet case intake" onSubmit={submit} aria-busy={busy}>
          <p className="eyebrow">New complaint · synthetic customers only</p>
          <h2>
            File a complaint for {current ? <span className="fig">{current.customer_id}</span> : "a customer"}
          </h2>
          <p className="muted">
            The agent works out what it's about, checks the customer's transactions, finds the policy that
            applies, proposes a remedy and drafts a reply. Refunds over {eur(THRESHOLD)} go to Approvals.
            Nothing is sent to the customer.
          </p>

          <div className="intake-row">
            <label>
              Date received
              <input type="date" value={received} max={today()} disabled={busy}
                     onChange={(e) => setReceived(e.target.value)} required />
            </label>
            <div className="accounts">
              <span className="label-like">Customer's accounts</span>
              <ul className="chips">
                {(current?.products ?? []).map((p) => <li key={p}>{label(p)}</li>)}
                {current && !current.products.length && <li className="muted">none on file</li>}
              </ul>
            </div>
          </div>

          <div className="label-row">
            <label htmlFor="complaint">Step 2 · the complaint, in the customer's words</label>
            {current?.example_complaint && (
              <button type="button" className="btn ghost small" disabled={busy}
                      onClick={() => setText(current.example_complaint ?? "")}>
                Fill in this customer's example
              </button>
            )}
          </div>
          <textarea id="complaint" value={text} onChange={(e) => setText(e.target.value)} onKeyDown={onKeyDown}
                    rows={8} maxLength={8000} required minLength={20} disabled={busy}
                    aria-describedby="complaint-help"
                    placeholder="e.g. I was charged twice for the same €201 purchase on my card last week." />
          <p id="complaint-help" className="field-help">
            <span className={chars > 0 && chars < 20 ? "warn" : ""}>
              {chars < 20 ? `At least 20 characters (${chars} so far)` : `${chars.toLocaleString()} characters`}
            </span>
            <span>Emails, phone numbers, links and long numbers are removed before any model sees the text.</span>
          </p>

          {error && <p className="error" role="alert">{error}</p>}
          <div className="intake-actions">
            <button className="btn approve" disabled={!ready}>
              {busy ? "The agent is working…" : "Resolve complaint"}
            </button>
            {!busy && <span className="hint"><kbd>⌘</kbd> <kbd>Enter</kbd></span>}
          </div>

          {busy && (
            <div className="progress" aria-live="polite">
              <ol className="steps">
                {STEPS.map((s, i) => (
                  <li key={s} className={i < step ? "done" : i === step ? "now" : ""}>{s}</li>
                ))}
              </ol>
              <p className="muted">
                {elapsed.toFixed(0)} s · usually 10–20 s. You'll be taken to the case when it's ready.
              </p>
            </div>
          )}
        </form>
      </main>
    </>
  );
}

/* ------------------------------------------------------------------ case sheet */

function CaseSheet({ me, threadId, run, justFiled, onDecided }: {
  me: Me; threadId: string; run?: CaseRun | null; justFiled?: boolean; onDecided: () => void;
}) {
  const [c, setC] = useState<CaseDetail | null>(null);
  const [error, setError] = useState("");
  const [stamp, setStamp] = useState<Decision | null>(null);
  const [copied, setCopied] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    api.detail(threadId).then(setC).catch(() => setError("This case couldn't be loaded. Try refreshing."));
  }, [threadId]);

  useEffect(() => { if (c) heading.current?.focus({ preventScroll: true }); }, [c]);

  if (error) return <p className="error" role="alert">{error}</p>;
  if (!c) return <div className="sheet case skeleton-sheet" aria-busy="true"><p className="muted">Loading case…</p></div>;

  const total = c.remedies
    .filter((r) => r.kind === "refund" || r.kind === "fee_reversal")
    .reduce((s, r) => s + Number(r.amount_eur), 0);
  const paid = (c.executed ?? []).reduce((s, e) => s + Number(e.amount_eur), 0);
  const awaiting = c.paused && c.approval_status === "pending";
  const ownFiling = Boolean(c.filed_by) && c.filed_by === me.user_id;
  const mayDecide = awaiting && can(me, "approval:decide") && !ownFiling;

  async function copyReply() {
    try {
      await navigator.clipboard.writeText(c?.draft?.reply ?? "");
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch { /* clipboard blocked */ }
  }

  return (
    <article className={`sheet case ${mayDecide ? "has-bar" : ""}`} aria-labelledby="case-title">
      {stamp && <div className={`stamp ${stamp}`} aria-hidden>{stamp}</div>}

      <NextStep c={c} run={run} me={me} total={total} paid={paid} awaiting={awaiting}
                ownFiling={ownFiling} mayDecide={mayDecide} justFiled={justFiled} />

      <header className="case-head">
        <div>
          <p className="eyebrow">
            Case {c.case_id} · customer {c.customer_id ?? "–"} · received {fmtDate(c.received_date)}
          </p>
          <h2 id="case-title" tabIndex={-1} ref={heading}>{c.triage.summary ?? "Complaint"}</h2>
          <ul className="chips" aria-label="What the agent worked out">
            {c.triage.product && <li title="Product">{label(c.triage.product)}</li>}
            {c.triage.issue && <li title="Issue">{label(c.triage.issue)}</li>}
            {(c.triage.flags ?? []).map((f) => <li key={f} className="flag" title="Needs care">{label(f)}</li>)}
          </ul>
          <p className="due-line">
            <Due date={c.deadline.due_date} type={c.deadline.type}
                 open={awaiting || run?.status === "escalated" || run?.status === "needs_approval"} />
          </p>
        </div>
        <Amount total={total} paid={awaiting ? null : paid} />
      </header>

      <section className="grid">
        <div>
          <h3>Proposed remedy</h3>
          {c.remedies.length ? (
            <ul className="remedies">
              {c.remedies.map((r, i) => (
                <li key={i}>
                  <span className="remedy-kind">{label(r.kind)}</span>
                  {Number(r.amount_eur) > 0 && <span className="fig">{eur(r.amount_eur)}</span>}
                  <p>{r.reason}</p>
                </li>
              ))}
            </ul>
          ) : <p className="muted">No remedy proposed.</p>}
          {c.rationale && <p className="rationale"><strong>Why: </strong>{c.rationale}</p>}

          <h3>The complaint</h3>
          <blockquote className="narrative">{c.narrative}</blockquote>

          {c.draft?.reply && (
            <>
              <h3 className="with-action">
                <span>Draft reply <span className="muted">· for a handler to check and send</span></span>
                <button className="btn ghost small" onClick={copyReply}>{copied ? "Copied ✓" : "Copy"}</button>
              </h3>
              <div className="reply">{c.draft.reply}</div>
              {c.draft.citations?.length ? (
                <p className="cites">Cites {c.draft.citations.map((x) => <span key={x} className="cite">{x}</span>)}</p>
              ) : null}
            </>
          )}
        </div>

        <div>
          <h3>Transactions checked <span className="muted">· {c.evidence.rows.length} found</span></h3>
          <EvidenceTable rows={c.evidence.rows} />
          {c.evidence.sql && (
            <details className="sql">
              <summary>Show the read-only query the agent ran</summary>
              <pre>{c.evidence.sql}</pre>
            </details>
          )}

          <h3>Policies applied <span className="muted">· click to read</span></h3>
          {c.policies.length ? (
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
          ) : <p className="muted">No policies retrieved.</p>}
        </div>
      </section>

      {mayDecide && (
        <DecisionForm me={me} threadId={threadId} total={total} onStale={onDecided}
                      onDone={(d) => { setStamp(d); setTimeout(onDecided, 1400); }} />
      )}
    </article>
  );
}

/** The one line that says where the case stands and what, if anything, you need to do. */
function NextStep({ c, run, me, total, paid, awaiting, ownFiling, mayDecide, justFiled }: {
  c: CaseDetail; run?: CaseRun | null; me: Me; total: number; paid: number; awaiting: boolean;
  ownFiling: boolean; mayDecide: boolean; justFiled?: boolean;
}) {
  let tone = "info";
  let title = "";
  let body = "";
  const status: CaseStatus | undefined = run?.status
    ?? (awaiting ? "needs_approval" : c.approval_status === "approved" ? "approved"
      : c.approval_status === "denied" ? "denied" : undefined);

  if (awaiting && mayDecide) {
    tone = "act";
    title = "Your decision is needed";
    body = `The agent proposes paying ${eur(total)}, which is ${eur(total - THRESHOLD)} over the ${eur(THRESHOLD)} limit. `
      + "Review the evidence, then approve or deny below.";
  } else if (awaiting && ownFiling) {
    tone = "wait";
    title = "Waiting for another approver";
    body = "You filed this case, so someone else must decide it (four-eyes rule, FP-RM-01 §2).";
  } else if (awaiting) {
    tone = "wait";
    title = "Waiting for an approver";
    body = can(me, "approval:decide")
      ? "This case is waiting for a decision."
      : `Refunds over ${eur(THRESHOLD)} need an approver. Your role can view this case but not decide it.`;
  } else if (status === "approved") {
    tone = "done";
    title = `Approved${run?.approver ? ` by ${run.approver}` : ""} · ${eur(paid)} paid`;
    body = c.draft?.reply ? "The reply below is ready for a handler to check and send." : "";
  } else if (status === "denied") {
    tone = "stop";
    title = `Refund denied${run?.approver ? ` by ${run.approver}` : ""}`;
    body = run?.decision_note ? `Reason: “${run.decision_note}”` : "";
  } else if (status === "completed") {
    tone = "done";
    title = paid > 0 ? `Resolved · ${eur(paid)} paid, within the limit` : "Resolved · no payment due";
    body = "No approval needed. The reply below is ready for a handler to check and send.";
  } else if (status === "escalated") {
    tone = "wait";
    title = "Handed to a person";
    const why = c.gate?.reasons?.length ? c.gate.reasons.join("; ")
      : (c.triage.flags ?? []).length ? `flagged: ${(c.triage.flags ?? []).map(label).join(", ")}` : "";
    body = `The agent didn't resolve this on its own${why ? ` (${why})` : ""}. A handler should take it from here.`;
  }
  if (!title) return null;

  const who = [
    run?.filed_by_name && `Filed by ${run.filed_by_name}`,
    run?.seconds && `agent took ${Number(run.seconds).toFixed(0)} s`,
    run?.decided_at && `decided ${ago(run.decided_at)}`,
  ].filter(Boolean).join(" · ");

  return (
    <section className={`nextstep ${tone}`} aria-label="Where this case stands" role={justFiled ? "status" : undefined}>
      {justFiled && <p className="just">Complaint filed. Here's what the agent did.</p>}
      <p className="ns-title">{title}</p>
      {body && <p className="ns-body">{body}</p>}
      {who && <p className="ns-who">{who}</p>}
    </section>
  );
}

function Amount({ total, paid }: { total: number; paid: number | null }) {
  // A ruler from €0 to twice the threshold, so "how far over the limit" is visible at a glance.
  const max = Math.max(THRESHOLD * 2, total * 1.1);
  const pct = Math.min(100, (total / max) * 100);
  const limit = (THRESHOLD / max) * 100;
  const over = total > THRESHOLD;
  return (
    <div className="amount" aria-label={`Proposed ${eur(total)}, approval limit ${eur(THRESHOLD)}`}>
      <span className="amount-label">{paid === null ? "Proposed payment" : "Proposed"}</span>
      <span className="amount-fig">{eur(total)}</span>
      <div className="rule" aria-hidden>
        <div className={`rule-fill ${over ? "" : "within"}`} style={{ width: `${pct}%` }} />
        <div className="rule-limit" style={{ left: `${limit}%` }}><span>{eur(THRESHOLD)} limit</span></div>
      </div>
      <span className={`amount-over ${over ? "" : "ok"}`}>
        {over ? `${eur(total - THRESHOLD)} over the limit: needs approval` : "Within the limit: no approval needed"}
      </span>
      {paid !== null && <span className="amount-paid">Paid <span className="fig">{eur(paid)}</span></span>}
    </div>
  );
}

function EvidenceTable({ rows }: { rows: Record<string, unknown>[] }) {
  if (!rows.length) return <p className="muted">No transactions returned for this customer and period.</p>;
  const preferred = ["ts", "amount_eur", "merchant", "type", "direction", "status", "reference", "txn_id"];
  const names: Record<string, string> = { txn_id: "Transaction", ts: "Date", amount_eur: "Amount" };
  const cols = preferred.filter((k) => k in rows[0]).concat(
    Object.keys(rows[0]).filter((k) => !preferred.includes(k)).slice(0, 2));
  return (
    <div className="table-wrap" tabIndex={0} aria-label="Transactions checked">
      <table>
        <thead><tr>{cols.map((k) => <th key={k} scope="col">{names[k] ?? label(k)}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {cols.map((k) => {
                const v = r[k];
                const s = v === null || v === undefined ? "–" : String(v);
                const isNum = k.includes("amount");
                return (
                  <td key={k} className={isNum ? "fig" : ""}>
                    {k === "ts" ? fmtDate(s) : isNum ? eur(s) : s}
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

function DecisionForm({ me, threadId, total, onDone, onStale }: {
  me: Me; threadId: string; total: number; onDone: (d: Decision) => void; onStale: () => void;
}) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<Decision | null>(null);
  const [msg, setMsg] = useState("");
  const [needNote, setNeedNote] = useState(false);
  const [done, setDone] = useState(false);
  const noteRef = useRef<HTMLInputElement>(null);

  async function decide(d: Decision) {
    if (d === "denied" && !note.trim()) {
      setNeedNote(true);
      setMsg("Add a short reason, then press Deny again.");
      noteRef.current?.focus();
      return;
    }
    setBusy(d);
    setMsg("");
    try {
      await api.decide(threadId, d, note.trim());
      setDone(true);
      setMsg(d === "approved" ? `Approved. ${eur(total)} is paid and the reply is drafted.`
                              : "Denied. The case continued with your reason recorded.");
      onDone(d);
    } catch (err) {
      setMsg(err instanceof ApiError && err.status === 409
        ? "Someone else has already decided this case. Refreshing…"
        : err instanceof ApiError && err.status === 403
          ? err.message
          : "Your decision couldn't be recorded. Nothing was paid. Try again.");
      if (err instanceof ApiError && err.status === 409) setTimeout(onStale, 1200);
    } finally {
      setBusy(null);
    }
  }

  return (
    <footer className="decision" aria-label="Your decision">
      <div className="fields">
        <p className="as">Recorded as <strong>{me.name}</strong></p>
        <label className="grow">
          Note <span className="muted">{needNote ? "(required to deny)" : "(optional, required to deny)"}</span>
          <input ref={noteRef} value={note} maxLength={1000} aria-invalid={needNote && !note.trim()}
                 placeholder="e.g. Duplicate charge confirmed in the transactions"
                 onChange={(e) => { setNote(e.target.value); if (e.target.value.trim()) setNeedNote(false); }} />
        </label>
      </div>
      <div className="actions">
        <button className="btn deny" disabled={busy !== null || done} onClick={() => decide("denied")}>
          {busy === "denied" ? "Recording…" : "Deny"}
        </button>
        <button className="btn approve" disabled={busy !== null || done} onClick={() => decide("approved")}>
          {busy === "approved" ? "Recording…" : `Approve ${eur(total)}`}
        </button>
      </div>
      <p className="status" role="status" aria-live="polite">{msg}</p>
    </footer>
  );
}
