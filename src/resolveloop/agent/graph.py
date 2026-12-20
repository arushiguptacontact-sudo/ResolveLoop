"""The agent graph: triage -> investigate -> decide -> gate -> respond.

The gate pauses (LangGraph interrupt) when a remedy totals more than €200; a checkpointer
persists the paused case and `resume()` continues it with the approver's decision.
"""

from __future__ import annotations

import secrets
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from resolveloop.agent import nodes
from resolveloop.agent.state import CaseState


def build_graph(checkpointer: Any = None):
    g = StateGraph(CaseState)
    g.add_node("triage", nodes.triage)
    g.add_node("investigate", nodes.investigate)
    g.add_node("decide", nodes.decide)
    g.add_node("gate", nodes.gate)
    g.add_node("respond", nodes.respond)
    g.add_edge(START, "triage")
    g.add_edge("triage", "investigate")
    g.add_edge("investigate", "decide")
    g.add_edge("decide", "gate")
    g.add_edge("gate", "respond")
    g.add_edge("respond", END)
    return g.compile(checkpointer=checkpointer)


def _config(thread_id: str, case_id: str) -> dict[str, Any]:
    return {"configurable": {"thread_id": thread_id}, "run_name": "resolve_case",
            "metadata": {"case_id": case_id}}


def run_case(state: CaseState, graph=None, thread_id: str | None = None) -> CaseState:
    """Run one complaint. If it pauses for approval, the result has `__interrupt__`."""
    from openinference.instrumentation import using_session

    graph = graph or build_graph(checkpointer=InMemorySaver())
    thread_id = thread_id or f"{state['case_id']}:{secrets.token_hex(4)}"
    with using_session(thread_id):
        out = graph.invoke(state, config=_config(thread_id, state["case_id"]))
    out.setdefault("gate", {}).setdefault("thread_id", thread_id)
    return out


def resume(graph, thread_id: str, case_id: str, decision: str, approver: str,
           note: str = "", approver_id: str | None = None) -> CaseState:
    """Continue a paused case with the approver's decision."""
    from openinference.instrumentation import using_session

    with using_session(thread_id):
        return graph.invoke(Command(resume={"decision": decision, "approver": approver,
                                            "note": note, "approver_id": approver_id}),
                            config=_config(thread_id, case_id))


def paused(result: CaseState) -> dict[str, Any] | None:
    intr = result.get("__interrupt__")
    return intr[0].value if intr else None


def summarise(result: CaseState) -> dict[str, Any]:
    usage = result.get("usage", [])
    return {
        "cost_usd": round(sum(u["cost_usd"] for u in usage), 6),
        "input_tokens": sum(u["input_tokens"] for u in usage),
        "output_tokens": sum(u["output_tokens"] for u in usage),
        "seconds": round(sum(t["seconds"] for t in result.get("timings", [])), 3),
    }
