"""Agent nodes: triage -> investigate -> decide -> gate -> respond.

Every model call goes through `llm.structured` (one seam, fakeable in tests).
Deadlines come from `policy.rules`, never from the model.
"""

import json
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
        ("system", SQL_SYSTEM.format(schema=sql_tool.SCHEMA_HINT)),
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

    query = f"{t['product']} {t['issue']}: {t['summary']}"
    hits = [h.model_dump() | {"citation": h.citation}
            for h in policy_search.search(query, k=5)]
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
    thread_id = _thread_id(state, config)
    info: dict[str, Any] = {"action": decision.action, "total_eur": str(decision.total_eur),
                            "reasons": decision.reasons, "thread_id": thread_id}

    if decision.action == "escalate":
        return {"gate": info, "executed": []}

    if decision.action == "needs_approval":
        ledger.request_approval(thread_id, state["case_id"], decision.total_eur, remedies)
        answer = interrupt({"case_id": state["case_id"], "thread_id": thread_id,
                            "total_eur": str(decision.total_eur),
                            "remedies": [r.model_dump(mode="json") for r in remedies],
                            "rationale": state.get("rationale", "")})
        verdict = answer.get("decision")
        ledger.record_decision(thread_id, verdict, answer.get("approver", "unknown"),
                               answer.get("note", ""))
        info["approval"] = {"decision": verdict, "approver": answer.get("approver")}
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
    retrieved = {h["citation"] for h in state.get("policy_hits", [])}
    unknown = [c for c in draft.citations if c not in retrieved]
    out = draft.model_dump() | {"unretrieved_citations": unknown}
    return {"draft": out, "usage": [usage.model_dump()]}
