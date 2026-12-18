"""Run one seeded case through the agent and print the result.

    uv run python -m resolveloop.run case-21470286
    uv run python -m resolveloop.run --random              # any seeded case
    uv run python -m resolveloop.run --random --approve    # auto-approve if it pauses (testing)
"""

from __future__ import annotations

import argparse
import json
import os

import psycopg
from langgraph.checkpoint.memory import InMemorySaver

from resolveloop.agent.graph import build_graph, paused, resume, run_case, summarise
from resolveloop.cases import load_case
from resolveloop.tracing import setup_tracing


def _random_case() -> str:
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        return conn.execute("SELECT case_id FROM cases ORDER BY random() LIMIT 1").fetchone()[0]


def main() -> None:
    ap = argparse.ArgumentParser(prog="resolveloop.run")
    ap.add_argument("case_id", nargs="?", default="--random")
    ap.add_argument("--random", action="store_true")
    ap.add_argument("--approve", action="store_true", help="auto-approve a paused case")
    args = ap.parse_args()

    traced = setup_tracing()
    case_id = _random_case() if args.random or args.case_id == "--random" else args.case_id
    graph = build_graph(checkpointer=InMemorySaver())
    result = run_case(load_case(case_id), graph=graph)
    pause = paused(result)
    if pause and args.approve:
        result = resume(graph, pause["thread_id"], case_id, "approved", "cli-test-approver")
        pause = None

    last_sql = (result.get("sql_runs") or [{}])[-1]
    print(json.dumps({
        "case_id": case_id,
        "status": "needs_approval" if pause else "completed",
        "triage": result.get("triage"),
        "deadline": result.get("deadline"),
        "sql": last_sql.get("sql"), "sql_ok": last_sql.get("ok"),
        "sql_attempts": len(result.get("sql_runs", [])), "rows": last_sql.get("row_count"),
        "policies": [h["citation"] for h in result.get("policy_hits", [])],
        "remedies": result.get("remedies"),
        "gate": result.get("gate"),
        "approval_request": pause,
        "draft": result.get("draft"),
        "metrics": summarise(result),
        "per_step": [{"node": t["node"], "seconds": t["seconds"]}
                     for t in result.get("timings", [])],
        "usage": [{k: u[k] for k in ("node", "model", "input_tokens", "output_tokens", "cost_usd")}
                  for u in result.get("usage", [])],
        "tracing": "Arize AX" if traced else "off",
    }, indent=2, ensure_ascii=False))
    if traced:
        from opentelemetry import trace

        trace.get_tracer_provider().force_flush()


if __name__ == "__main__":
    main()
