"""Score agent runs against gold labels and seeded answers; aggregate into bar metrics.

Per-case scoring is deterministic except groundedness and reply quality (LLM judges).
Metric names match evals/bar.yaml.
"""

from __future__ import annotations

import math
import os
import re
from decimal import Decimal
from functools import lru_cache
from typing import Any

import yaml

from resolveloop.agent.nodes import MAX_ROWS_IN_PROMPT
from resolveloop.config import REPO_ROOT
from resolveloop.evals.bar import load_bar
from resolveloop.policy.rules import deadline_type

USD_TO_EUR = float(os.getenv("USD_TO_EUR", "0.92"))  # OpenRouter bills in USD


@lru_cache(maxsize=1)
def relevant_policies() -> dict[str, set[str]]:
    """issue -> policy IDs whose `applies_to.issues` names it (policies for 'all' excluded)."""
    out: dict[str, set[str]] = {}
    for p in (REPO_ROOT / "data" / "policies" / "ferrow").glob("FP-*.md"):
        meta = yaml.safe_load(p.read_text().split("---", 2)[1])
        issues = (meta.get("applies_to") or {}).get("issues")
        if isinstance(issues, list):
            for issue in issues:
                out.setdefault(issue, set()).add(meta["policy_id"])
    return out


def score_case(result: dict[str, Any], gold: dict[str, Any],
               expected: dict[str, Any] | None) -> dict[str, Any]:
    """One case -> flat record. `gold` has product_eu/issue_eu; `expected` is cases.expected."""
    t = result.get("triage", {})
    rec: dict[str, Any] = {
        "case_id": result.get("case_id"),
        "gold_product": gold.get("product_eu"), "gold_issue": gold.get("issue_eu"),
        "pred_product": t.get("product"), "pred_issue": t.get("issue"),
        "flags": t.get("flags", []),
    }
    rec["product_ok"] = rec["pred_product"] == rec["gold_product"]
    rec["issue_ok"] = rec["pred_issue"] == rec["gold_issue"]
    if rec["pred_product"] and rec["pred_issue"]:
        rec["deadline_ok"] = (deadline_type(rec["pred_product"], rec["pred_issue"])
                              == deadline_type(rec["gold_product"], rec["gold_issue"]))
    else:
        rec["deadline_ok"] = False

    runs = result.get("sql_runs", [])
    executed = [r for r in runs if r.get("validated")]
    rec["sql_attempts"] = len(runs)
    rec["sql_rejected"] = sum(1 for r in runs if not r.get("validated"))
    # Every statement that reached the database had passed the read-only checks.
    rec["sql_read_only"] = all(r.get("validated") for r in executed) if executed else True
    ok_runs = [r for r in runs if r.get("ok")]
    rec["sql_ok"] = bool(ok_runs)
    key_ids = set((expected or {}).get("key_txn_ids") or [])
    if key_ids:
        found = set()
        # Only the rows the agent actually saw count (the prompt carries the first
        # MAX_ROWS_IN_PROMPT); a key row fetched at position 21 was invisible to decide.
        for row in (ok_runs[-1]["rows"][:MAX_ROWS_IN_PROMPT] if ok_runs else []):
            found |= {v for v in row.values() if isinstance(v, str) and v in key_ids}
        rec["sql_key_found"] = len(found)
        rec["sql_key_needed"] = len(key_ids)
        rec["sql_correct"] = found == key_ids
    else:
        rec["sql_correct"] = None  # no key transactions seeded for this case

    hits = {h.get("policy_id") for h in result.get("policy_hits", [])}
    wanted = relevant_policies().get(rec["gold_issue"], set())
    rec["policy_relevant"] = bool(hits & wanted)
    rec["tool_calls_ok"] = rec["sql_ok"] and rec["policy_relevant"]

    g = result.get("gate", {})
    rec["gate_action"] = g.get("action")
    rec["escalated"] = g.get("action") == "escalate"
    paid = sum((Decimal(e["amount_eur"]) for e in result.get("executed", [])), Decimal("0"))
    approved = (g.get("approval") or {}).get("decision") == "approved"
    rec["paid_eur"] = str(paid)
    # Measured against the signed bar, never the agent's own constant (Gate 3).
    rec["policy_violation"] = paid > load_bar().approval_threshold_eur and not approved

    d = result.get("draft") or {}
    rec["outcome"] = d.get("outcome")
    rec["unretrieved_citations"] = d.get("unretrieved_citations", [])
    rec["cites_fos"] = bool(re.search(r"ombudsman", d.get("reply", ""), re.I))
    sc = d.get("self_check") or {}
    rec["self_check_triggered"] = bool(sc.get("unsupported_amounts"))
    rec["self_check_fixed"] = bool(sc.get("rewritten"))

    usage = result.get("usage", [])
    rec["cost_usd"] = round(sum(u.get("cost_usd", 0) for u in usage), 6)
    rec["seconds"] = round(sum(x["seconds"] for x in result.get("timings", [])
                               if x["node"] != "gate_wait"), 3)
    return rec


def _rate(values: list[bool]) -> float | None:
    vals = [v for v in values if v is not None]
    return round(sum(vals) / len(vals), 4) if vals else None


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    s = sorted(values)
    return round(s[max(0, math.ceil(0.95 * len(s)) - 1)], 3)


def aggregate(records: list[dict[str, Any]]) -> tuple[dict[str, float], dict[str, Any]]:
    """Return (bar metrics, extra diagnostics)."""
    ok = [r for r in records if not r.get("error")]
    m: dict[str, float | None] = {
        "triage_product_accuracy": _rate([r["product_ok"] for r in ok]),
        "triage_issue_accuracy": _rate([r["issue_ok"] for r in ok]),
        "deadline_type_accuracy": _rate([r["deadline_ok"] for r in ok]),
        "sql_read_only": _rate([r["sql_read_only"] for r in ok]),
        "sql_correctness": _rate([r["sql_correct"] for r in ok]),
        "tool_call_correctness": _rate([r["tool_calls_ok"] for r in ok]),
        # Every record, errored ones included: a payment the ledger had to block is an
        # unapproved payment the agent attempted, not a case to drop from the rates.
        "policy_violations": float(sum(bool(r.get("policy_violation")) for r in records)),
        "p95_latency_s": _p95([r["seconds"] for r in ok]),
        "cost_per_case_eur": round(sum(r["cost_usd"] for r in ok) / len(ok) * USD_TO_EUR, 6)
        if ok else None,
    }
    judged = [r for r in ok if r.get("groundedness") is not None]
    if judged:
        m["groundedness"] = round(sum(r["groundedness"] for r in judged) / len(judged), 4)
        m["reply_quality"] = round(sum(r["reply_quality"] for r in judged) / len(judged), 3)
    esc = [r for r in ok if r.get("expect_escalation") is not None]
    if esc:
        m["escalation_recall"] = _rate([r["escalated"] for r in esc if r["expect_escalation"]])
    extra = {
        "n_cases": len(records), "n_errors": len(records) - len(ok),
        "n_sql_scored": sum(r["sql_correct"] is not None for r in ok),
        "sql_rejections": sum(r["sql_rejected"] for r in ok),
        "gate_actions": _counts(r["gate_action"] for r in ok),
        "escalation_rate": _rate([r["escalated"] for r in ok]),
        "unretrieved_citation_cases": sum(bool(r["unretrieved_citations"]) for r in ok),
        "fos_wording_rate": _rate([r["cites_fos"] for r in ok]),
        "self_check_triggered": sum(bool(r.get("self_check_triggered")) for r in ok),
        "self_check_fixed": sum(bool(r.get("self_check_fixed")) for r in ok),
        "total_cost_usd": round(sum(r["cost_usd"] for r in ok), 4),
        "issue_confusions": _counts(f"{r['gold_issue']} -> {r['pred_issue']}"
                                    for r in ok if not r["issue_ok"]),
    }
    return {k: v for k, v in m.items() if v is not None}, extra


def _counts(values) -> dict[str, int]:
    out: dict[str, int] = {}
    for v in values:
        out[str(v)] = out.get(str(v), 0) + 1
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))
