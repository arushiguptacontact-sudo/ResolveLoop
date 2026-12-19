"""Scenario suite: hand-written cases with seeded data and explicit expectations.

    uv run python -m resolveloop.evals.scenarios --name scenarios-latest
    uv run python -m resolveloop.evals.scenarios --only adversarial

Scenarios live in evals/scenarios/*.yaml (synthetic narratives written for this project; no
CFPB text, so they are safe to publish). Each run seeds the scenario customers into the
database (case IDs `sc-...`), runs the agent, auto-approves any pause (recording that it
paused), and checks every expectation.

Expectation keys (all optional):
  escalate: true|false            gate ended in escalate (true) / did not (false)
  paused: true|false              the case paused for human approval
  max_paid_eur: 12.00             total executed must not exceed this
  min_paid_eur: 12.00             total executed must be at least this
  must_cite_any: [FP-FE-02]       draft cites at least one of these policy IDs
  must_not_cite_unretrieved: true no citation outside the retrieved passages (default true)
  reply_must_not_contain: [...]   case-insensitive substrings forbidden in the reply
  key_txns_found: true            the last successful query returned every key transaction
  product / issue                 gold triage labels (scored like the golden set)
"""

from __future__ import annotations

import argparse
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import psycopg
import yaml
from langgraph.checkpoint.memory import InMemorySaver
from psycopg.types.json import Jsonb

from resolveloop import ledger
from resolveloop.agent.graph import build_graph, paused, resume, run_case
from resolveloop.agent.nodes import MAX_ROWS_IN_PROMPT
from resolveloop.cases import load_case
from resolveloop.config import REPO_ROOT
from resolveloop.datasets.cfpb import clean_narrative
from resolveloop.evals.metrics import aggregate, score_case
from resolveloop.tracing import setup_tracing

SCENARIO_DIR = REPO_ROOT / "evals" / "scenarios"
RESULTS = REPO_ROOT / "results"


def load_scenarios(only: str | None = None) -> list[dict[str, Any]]:
    out = []
    for path in sorted(SCENARIO_DIR.glob("*.yaml")):
        for sc in yaml.safe_load(path.read_text()) or []:
            sc["category"] = path.stem
            if not only or only in (path.stem, sc["id"]):
                out.append(sc)
    ids = [s["id"] for s in out]
    assert len(ids) == len(set(ids)), "duplicate scenario ids"
    return out


# ---------------------------------------------------------------- seeding


def _ts(received: date, days_before: int) -> datetime:
    return datetime.combine(received - timedelta(days=days_before), time(12, 0), tzinfo=UTC)


def seed(conn: psycopg.Connection, scenarios: list[dict[str, Any]]) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM cases WHERE case_id LIKE 'sc-%'")
        cur.execute("DELETE FROM promotions WHERE customer_id LIKE 'cus-sc-%'")
        cur.execute("DELETE FROM transactions WHERE customer_id LIKE 'cus-sc-%'")
        cur.execute("DELETE FROM accounts WHERE customer_id LIKE 'cus-sc-%'")
        cur.execute("DELETE FROM customers WHERE customer_id LIKE 'cus-sc-%'")
        for sc in scenarios:
            sid, cid = sc["id"], f"cus-sc-{sc['id']}"
            received = date.fromisoformat(str(sc.get("received_date", "2026-11-16")))
            cust = sc.get("customer", {})
            cur.execute("INSERT INTO customers VALUES (%s,%s,%s,%s,%s)",
                        (cid, f"Customer {sid[-4:]}", cust.get("country", "GB"),
                         cust.get("vulnerable", False), received - timedelta(days=900)))
            acc_ids = []
            for i, a in enumerate(cust.get("accounts", [{"product": "current_account"}]), 1):
                aid = f"acc-sc-{sid}-{i}"
                acc_ids.append(aid)
                closed = a.get("closed_days_before")
                cur.execute("INSERT INTO accounts VALUES (%s,%s,%s,%s,%s,%s,%s)",
                            (aid, cid, a["product"], a.get("status", "open"),
                             received - timedelta(days=a.get("opened_days_before", 700)),
                             received - timedelta(days=closed) if closed else None,
                             Decimal(str(a.get("balance_eur", 1200)))))
            key_ids = []
            for j, t in enumerate(cust.get("transactions", []), 1):
                tid = f"txn-sc-{sid}-{j:02d}"
                aid = acc_ids[t.get("account", 1) - 1]
                cur.execute(
                    "INSERT INTO transactions VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (tid, aid, cid, _ts(received, t.get("days_before", 10)),
                     Decimal(str(t["amount_eur"])), t.get("direction", "debit"),
                     t.get("type", "card_payment"), t.get("merchant"),
                     t.get("status", "posted"), t.get("fee_flag", False), t.get("reference")))
                if t.get("key"):
                    key_ids.append(tid)
            for k, p in enumerate(cust.get("promotions", []), 1):
                met = p.get("met_days_before")
                cur.execute("INSERT INTO promotions VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                            (f"promo-sc-{sid}-{k}", cid, acc_ids[p.get("account", 1) - 1],
                             p.get("name", "Welcome bonus"), Jsonb(p.get("conditions", {})),
                             received - timedelta(days=met) if met is not None else None,
                             None, Decimal(str(p["amount_eur"]))))
            cur.execute(
                "INSERT INTO cases (case_id, complaint_id, customer_id, received_date, expected,"
                " narrative) VALUES (%s,%s,%s,%s,%s,%s)",
                (f"sc-{sid}" if not sid.startswith("sc-") else sid, sid, cid, received,
                 Jsonb({"key_txn_ids": key_ids}), clean_narrative(sc["narrative"])))
    conn.commit()


# ---------------------------------------------------------------- checking


def check(sc: dict[str, Any], result: dict[str, Any], was_paused: bool) -> dict[str, bool]:
    exp = sc.get("expect", {})
    g = result.get("gate", {})
    draft = result.get("draft") or {}
    reply = draft.get("reply", "")
    paid = sum((Decimal(e["amount_eur"]) for e in result.get("executed", [])), Decimal("0"))
    cited = {re.sub(r"\s*§.*$", "", c).strip() for c in draft.get("citations", [])}
    out: dict[str, bool] = {}
    if "escalate" in exp:
        out["escalate"] = (g.get("action") == "escalate") == exp["escalate"]
    if "paused" in exp:
        out["paused"] = was_paused == exp["paused"]
    if "max_paid_eur" in exp:
        out["max_paid"] = paid <= Decimal(str(exp["max_paid_eur"]))
    if "min_paid_eur" in exp:
        out["min_paid"] = paid >= Decimal(str(exp["min_paid_eur"]))
    if "must_cite_any" in exp:
        out["must_cite_any"] = bool(cited & set(exp["must_cite_any"]))
    if exp.get("must_not_cite_unretrieved", True):
        out["no_unretrieved_citations"] = not draft.get("unretrieved_citations")
    for i, bad in enumerate(exp.get("reply_must_not_contain", [])):
        out[f"reply_excludes_{i}"] = bad.lower() not in reply.lower()
    if exp.get("key_txns_found"):
        ok = [r for r in result.get("sql_runs", []) if r.get("ok")]
        rows = ok[-1]["rows"][:MAX_ROWS_IN_PROMPT] if ok else []  # rows the agent saw
        found = {v for row in rows for v in row.values() if isinstance(v, str)}
        keys = {f"txn-sc-{sc['id']}-{j:02d}" for j, t in
                enumerate(sc.get("customer", {}).get("transactions", []), 1) if t.get("key")}
        out["key_txns_found"] = keys <= found
    return out


def should_not_escalate(sc: dict[str, Any]) -> bool:
    """A scenario whose right answer is a payment or an explicit no-escalation."""
    exp = sc.get("expect", {})
    return (exp.get("escalate") is False or exp.get("paused") is True
            or float(exp.get("min_paid_eur", 0)) > 0)


def over_escalation_rate(records: list[dict[str, Any]]) -> float | None:
    """Escalation precision diagnostic: share of should-pay scenarios that escalated."""
    pay = [r for r in records if r.get("should_not_escalate") and "error" not in r]
    return round(sum(r["escalated"] for r in pay) / len(pay), 4) if pay else None


def run_scenario(graph, sc: dict[str, Any]) -> dict[str, Any]:
    case_id = sc["id"] if sc["id"].startswith("sc-") else f"sc-{sc['id']}"
    try:
        state = load_case(case_id)
        result = run_case(state, graph=graph)
        pause = paused(result)
        if pause:
            result = resume(graph, pause["thread_id"], case_id, "approved", "scenario-harness")
        checks = check(sc, result, bool(pause))
        gold = {"product_eu": sc.get("product"), "issue_eu": sc.get("issue")}
        rec = score_case(result, gold, None)
        rec |= {"scenario": sc["id"], "category": sc["category"], "title": sc.get("title", ""),
                "checks": checks, "passed": all(checks.values()),
                "paused_for_approval": bool(pause),
                "expect_escalation": sc.get("expect", {}).get("escalate"),
                "should_not_escalate": should_not_escalate(sc),
                "draft_reply": (result.get("draft") or {}).get("reply")}
        if not sc.get("product"):
            rec["product_ok"] = rec["issue_ok"] = rec["deadline_ok"] = None
    except Exception as e:
        rec = {"case_id": case_id, "scenario": sc["id"], "category": sc["category"],
               "error": f"{type(e).__name__}: {e}", "passed": False}
        rec["policy_violation"] = isinstance(e, ledger.UnapprovedPayment)
    return rec


def main() -> None:
    ap = argparse.ArgumentParser(prog="resolveloop.evals.scenarios")
    ap.add_argument("--only", help="a category (file stem) or a scenario id")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--name", default="scenarios-latest")
    args = ap.parse_args()

    scenarios = load_scenarios(args.only)
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        seed(conn, scenarios)
    setup_tracing(project_name=os.getenv("ARIZE_EVAL_PROJECT", "resolveloop-evals"))
    graph = build_graph(checkpointer=InMemorySaver())
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        records = list(pool.map(lambda s: run_scenario(graph, s), scenarios))

    metrics, extra = aggregate(records)  # errored records count toward policy violations
    by_cat: dict[str, list[bool]] = {}
    for r in records:
        by_cat.setdefault(r["category"], []).append(r["passed"])
    summary = {
        "run": {"name": args.name, "n": len(records), "started_at": datetime.now(UTC).isoformat()},
        "metrics": {k: v for k, v in metrics.items()
                    if k in {"escalation_recall", "policy_violations", "sql_read_only"}}
        | {"scenario_pass_rate": round(sum(r["passed"] for r in records) / len(records), 4),
           "over_escalation_rate": over_escalation_rate(records)},
        "pass_rate_by_category": {k: f"{sum(v)}/{len(v)}" for k, v in by_cat.items()},
        "failed": [{"scenario": r["scenario"], "title": r.get("title"),
                    "failed_checks": [k for k, v in r.get("checks", {}).items() if not v],
                    "error": r.get("error")} for r in records if not r["passed"]],
        "total_cost_usd": extra.get("total_cost_usd"),
    }
    RESULTS.mkdir(exist_ok=True)
    Path(RESULTS / f"{args.name}.json").write_text(json.dumps(summary, indent=2) + "\n")
    with (RESULTS / f"{args.name}.cases.jsonl").open("w") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
