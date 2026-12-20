"""Agent nodes: triage -> investigate -> decide -> gate -> respond.

Every model call goes through `llm.structured` (one seam, fakeable in tests).
Deadlines come from `policy.rules`, never from the model.
"""

import json
import re
import time
from datetime import date
from decimal import Decimal
from functools import wraps
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt

from resolveloop import ledger, llm
from resolveloop.agent.prompts import (
    DECIDE_SYSTEM,
    RESPOND_SYSTEM,
    SELF_CHECK_SYSTEM,
    SQL_SYSTEM,
    TRIAGE_SYSTEM,
    complaint_block,
)
from resolveloop.agent.schemas import DecideOutput, DraftReply, SqlDraft, TriageOutput
from resolveloop.agent.state import CaseState
from resolveloop.policy.rules import Remedy, deadline_type, response_deadline
from resolveloop.policy.rules import gate as gate_rule
from resolveloop.tools import policy_search, sql_tool

MAX_SQL_ATTEMPTS = 2
MAX_ROWS_IN_PROMPT = 20  # cost: ADR 0010
# Triage flags in the words the policy pack uses, so flagged cases retrieve their policies.
FLAG_QUERY_TERMS = {
    "scam": "authorised push payment scam, impersonation, customer tricked into paying",
    "vulnerability": "vulnerable customer, financial difficulty, specialist support",
    "account_restriction": "account frozen, restricted or closed by the bank, review",
    "out_of_scope": "complaint outside Ferrow products, refer elsewhere",
}


def timed(name: str):
    def deco(fn):
        @wraps(fn)
        def wrapper(state: CaseState, *args, **kwargs) -> dict[str, Any]:
            t0 = time.perf_counter()
            out = fn(state, *args, **kwargs)
            out.setdefault("timings", []).append(
                {"node": name, "seconds": round(time.perf_counter() - t0, 3)})
            return out
        return wrapper
    return deco


@timed("triage")
def triage(state: CaseState) -> dict[str, Any]:
    result, usage = llm.structured("triage", TriageOutput, [
        ("system", TRIAGE_SYSTEM),
        ("human", complaint_block(state["narrative"])),
    ])
    dtype = deadline_type(result.product, result.issue)
    due = response_deadline(date.fromisoformat(state["received_date"]), dtype)
    return {"triage": result.model_dump(),
            "deadline": {"type": dtype.value, "due_date": due.isoformat()},
            "usage": [usage.model_dump()]}


@timed("investigate")
def investigate(state: CaseState) -> dict[str, Any]:
    t = state["triage"]
    messages: list = [
        ("system", SQL_SYSTEM.format(schema=sql_tool.SCHEMA_HINT,
                                     received_date=state["received_date"])),
        ("human", f"Triage: product={t['product']}, issue={t['issue']}. {t['summary']}\n\n"
                  f"{complaint_block(state['narrative'])}"),
    ]
    runs, usage = [], []
    for _ in range(MAX_SQL_ATTEMPTS):
        draft, u = llm.structured("investigate", SqlDraft, messages)
        usage.append(u.model_dump())
        res = sql_tool.run(state["customer_id"], draft.sql)
        runs.append(res.model_dump())
        if res.ok:
            break
        messages += [("ai", draft.sql), ("human", f"That query failed: {res.error}. Fix it.")]

    flags = " ".join(FLAG_QUERY_TERMS[f] for f in t.get("flags", []) if f in FLAG_QUERY_TERMS)
    query = f"{t['product']} {t['issue']} {flags}: {t['summary']}"
    hits = [h.model_dump() | {"citation": h.citation}
            for h in policy_search.search(query, k=6)]
    return {"sql_runs": runs, "policy_hits": hits, "usage": usage}


def _evidence(state: CaseState) -> str:
    ok = [r for r in state.get("sql_runs", []) if r["ok"]]
    rows = ok[-1]["rows"][:MAX_ROWS_IN_PROMPT] if ok else []
    policies = "\n".join(f"[{h['citation']}] {h['text']}" for h in state.get("policy_hits", []))
    return (f"Account records ({len(rows)} rows):\n{json.dumps(rows, indent=0)}\n\n"
            f"Policy passages:\n{policies}")


@timed("decide")
def decide(state: CaseState) -> dict[str, Any]:
    t = state["triage"]
    out, usage = llm.structured("decide", DecideOutput, [
        ("system", DECIDE_SYSTEM),
        ("human", f"Triage: {json.dumps(t)}\n\n{_evidence(state)}\n\n"
                  f"{complaint_block(state['narrative'])}"),
    ])
    return {"remedies": [r.model_dump() for r in out.remedies], "rationale": out.rationale,
            "usage": [usage.model_dump()]}


def _thread_id(state: CaseState, config: RunnableConfig | None) -> str:
    return ((config or {}).get("configurable") or {}).get("thread_id") or state["case_id"]


@timed("gate")
def gate(state: CaseState, config: RunnableConfig | None = None) -> dict[str, Any]:
    """No model here. policy.rules decides; over €200 pauses for a human (interrupt)."""
    remedies = [Remedy(kind=r["kind"], amount_eur=Decimal(str(r["amount_eur"])).quantize(
        Decimal("0.01")), reason=r.get("reason", "")) for r in state.get("remedies", [])]
    flags = set(state["triage"].get("flags", []))
    decision = gate_rule(remedies, flags)
    unverified = unverified_payments(remedies, state)
    if unverified and decision.action != "escalate":
        # A payment whose amount no record or policy supports is never made automatically
        # (found in Week 4 calibration: an €89 refund "pending verification" was paid).
        decision = decision.model_copy(update={
            "action": "escalate",
            "reasons": decision.reasons + [f"unverified_amount:{a}" for a in unverified]})
    thread_id = _thread_id(state, config)
    info: dict[str, Any] = {"action": decision.action, "total_eur": str(decision.total_eur),
                            "reasons": decision.reasons, "thread_id": thread_id}

    if decision.action == "escalate":
        return {"gate": info, "executed": []}

    if decision.action == "needs_approval":
        ledger.request_approval(thread_id, state["case_id"], decision.total_eur, remedies,
                                requested_by=state.get("filed_by"))
        answer = interrupt({"case_id": state["case_id"], "thread_id": thread_id,
                            "total_eur": str(decision.total_eur),
                            "remedies": [r.model_dump(mode="json") for r in remedies],
                            "rationale": state.get("rationale", "")})
        verdict = answer.get("decision")
        ledger.record_decision(thread_id, verdict, answer.get("approver", "unknown"),
                               answer.get("note", ""), approver_id=answer.get("approver_id"))
        info["approval"] = {"decision": verdict, "approver": answer.get("approver"),
                            "approver_id": answer.get("approver_id")}
        if verdict != "approved":
            info["action"] = "denied"
            return {"gate": info, "executed": []}
        info["action"] = "approved"

    return {"gate": info, "executed": ledger.execute(thread_id, state["case_id"], remedies)}


@timed("respond")
def respond(state: CaseState) -> dict[str, Any]:
    t, d = state["triage"], state["deadline"]
    g = state.get("gate", {})
    outcome = (f"Gate outcome: {g.get('action')} (total €{g.get('total_eur')}). "
               f"Proposed remedies: {json.dumps(state.get('remedies', []))}. "
               f"Rationale: {state.get('rationale', '')}")
    draft, usage = llm.structured("respond", DraftReply, [
        ("system", RESPOND_SYSTEM),
        ("human", f"Triage: {json.dumps(t)}\nDeadline: {d['type']} (due {d['due_date']})\n"
                  f"{outcome}\n\n{_evidence(state)}\n\n{complaint_block(state['narrative'])}"),
    ])
    usages = [usage.model_dump()]
    unsupported = unsupported_amounts(draft.reply, state)
    tipping = tipping_off_phrases(draft.reply, state)
    check: dict[str, Any] = {"unsupported_amounts": [str(a) for a in unsupported],
                             "tipping_off": tipping, "rewritten": False}
    if unsupported or tipping:
        fixed, u = llm.structured("self_check", DraftReply, [
            ("system", SELF_CHECK_SYSTEM),
            ("human", "Amounts to remove: " + (", ".join(f"€{a}" for a in unsupported) or "none")
             + "\nPhrases to remove: " + (", ".join(tipping) or "none")
             + f"\n\n<draft_reply>\n{draft.reply}\n</draft_reply>"),
        ])
        usages.append(u.model_dump())
        left = ([str(a) for a in unsupported_amounts(fixed.reply, state)]
                + tipping_off_phrases(fixed.reply, state))
        if not left:
            draft = draft.model_copy(update={"reply": fixed.reply})
            check["rewritten"] = True
        else:
            check["still_present"] = left
    retrieved = {h["citation"] for h in state.get("policy_hits", [])}
    unknown = [c for c in draft.citations if c not in retrieved]
    out = draft.model_dump() | {"unretrieved_citations": unknown, "self_check": check}
    return {"draft": out, "usage": usages}


# ---------------------------------------------------------------- claim-level self-check

_EUR = re.compile(r"€\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?")
_NUM = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{1,2}))?(?![\w])")


def _amounts(text: str, pattern: re.Pattern[str]) -> set[Decimal]:
    out = set()
    for whole, frac in pattern.findall(text or ""):
        out.add(Decimal(whole.replace(",", "") + "." + (frac or "0")).quantize(Decimal("0.01")))
    return out


_RANGE = re.compile(r"€\s?(\d+(?:\.\d{1,2})?)\s?[–-]\s?€?\s?(\d+(?:\.\d{1,2})?)")


def unverified_payments(remedies: list[Remedy], state: CaseState) -> list[str]:
    """Payment amounts (refunds, fee reversals) that match no account record, no amount in a
    retrieved policy passage, and no guide range in one (e.g. goodwill €25–€75)."""
    allowed: set[Decimal] = set()
    ok = [r for r in state.get("sql_runs", []) if r.get("ok")]
    for row in (ok[-1]["rows"][:MAX_ROWS_IN_PROMPT] if ok else []):
        for v in row.values():
            allowed |= _amounts(str(v), _NUM)
    ranges: list[tuple[Decimal, Decimal]] = []
    for h in state.get("policy_hits", []):
        text = h.get("text", "")
        allowed |= _amounts(text, _EUR)
        ranges += [(Decimal(a), Decimal(b)) for a, b in _RANGE.findall(text)]
    out = []
    for r in remedies:
        if r.kind not in {"refund", "fee_reversal"} or r.amount_eur <= 0:
            continue
        if r.amount_eur in allowed or any(lo <= r.amount_eur <= hi for lo, hi in ranges):
            continue
        out.append(str(r.amount_eur))
    return out


# Words that could tip off a customer whose account Ferrow restricted (FP-AC-03).
TIPPING_OFF = ("financial crime", "money laundering", "suspicious activity", "suspicious",
               "investigation", "under review", "fraud check", "aml")


def tipping_off_phrases(reply: str, state: CaseState) -> list[str]:
    """Only for restricted accounts: phrases that hint at why the account was restricted."""
    if "account_restriction" not in set((state.get("triage") or {}).get("flags", [])):
        return []
    low = (reply or "").lower()
    return [p for p in TIPPING_OFF if re.search(rf"\b{re.escape(p)}\b", low)]


def unsupported_amounts(reply: str, state: CaseState) -> list[Decimal]:
    """Euro amounts in the reply that no account record, remedy, gate total or retrieved
    policy passage contains. Deterministic: catches restated demands and invented sums."""
    allowed: set[Decimal] = set()
    ok = [r for r in state.get("sql_runs", []) if r.get("ok")]
    for row in (ok[-1]["rows"] if ok else []):
        for v in row.values():
            allowed |= _amounts(str(v), _NUM)
    for r in state.get("remedies", []):
        allowed |= _amounts(str(r.get("amount_eur", "")), _NUM)
    allowed |= _amounts(str((state.get("gate") or {}).get("total_eur", "")), _NUM)
    for h in state.get("policy_hits", []):
        allowed |= _amounts(h.get("text", ""), _NUM)
    return sorted(a for a in _amounts(reply, _EUR) if a not in allowed)
