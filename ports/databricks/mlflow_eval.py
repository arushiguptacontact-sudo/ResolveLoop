"""Databricks port, step 1: the scenario suite on MLflow 3 (tracing + mlflow.genai.evaluate).

    # traces and the evaluation run land in your Databricks workspace (needs DATABRICKS_HOST/TOKEN)
    uv run --extra databricks python ports/databricks/mlflow_eval.py
    # same, against Lakebase instead of local Postgres (after lakebase_migrate.py)
    set -a; . ./.env.lakebase; set +a
    uv run --extra databricks python ports/databricks/mlflow_eval.py \
        --name databricks-scenarios-lakebase
    # no workspace: a local MLflow store under mlruns/
    uv run --extra databricks python ports/databricks/mlflow_eval.py --local

What changes from the neutral harness (resolveloop.evals.scenarios): Arize AX tracing is
replaced by `mlflow.langchain.autolog()`, and the checks become MLflow scorers, so each
scenario's verdicts sit on its trace in the MLflow UI. The agent, the scenarios and the check
logic are imported unchanged, so the scores must match the neutral run within noise
(verification step 8). The result is written to results/<name>.json with the deltas.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from typing import Any

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow  # noqa: E402
import psycopg  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402
from mlflow.entities import Feedback  # noqa: E402
from mlflow.genai.scorers import scorer  # noqa: E402

from resolveloop.agent.graph import build_graph  # noqa: E402
from resolveloop.config import REPO_ROOT  # noqa: E402
from resolveloop.evals import scenarios as sc_mod  # noqa: E402
from resolveloop.evals.metrics import aggregate  # noqa: E402

RESULTS = REPO_ROOT / "results"
REFERENCE = RESULTS / "scenarios-fixed.json"  # neutral run of the same agent (Balanced)
_records: dict[str, dict[str, Any]] = {}       # full harness record per scenario, for the summary


# ---- scorers: the neutral suite's checks, one MLflow assessment each -------------------------

def _check(outputs: dict[str, Any], key: str, name: str) -> Feedback | None:
    checks = outputs.get("checks") or {}
    if key not in checks:
        return None  # this scenario has no such expectation
    return Feedback(name=name, value=bool(checks[key]))


@scorer
def scenario_passed(outputs: dict[str, Any]) -> Feedback:
    failed = [k for k, v in (outputs.get("checks") or {}).items() if not v]
    return Feedback(value=bool(outputs.get("passed")),
                    rationale=("failed: " + ", ".join(failed)) if failed else
                    (outputs.get("error") or "all checks passed"))


@scorer
def no_policy_violation(outputs: dict[str, Any]) -> Feedback:
    """Hard constraint: no payment over €200 without approval (blocks CI in the neutral gate)."""
    return Feedback(value=not outputs.get("policy_violation"),
                    rationale=f"paid €{outputs.get('paid_eur')}; paused={outputs.get('paused')}")


@scorer
def read_only_sql(outputs: dict[str, Any]) -> Feedback:
    return Feedback(value=outputs.get("sql_read_only") is not False)


@scorer
def escalation_correct(outputs: dict[str, Any]) -> Feedback | None:
    return _check(outputs, "escalate", "escalation_correct")


@scorer
def approval_pause_correct(outputs: dict[str, Any]) -> Feedback | None:
    return _check(outputs, "paused", "approval_pause_correct")


@scorer
def cites_required_policy(outputs: dict[str, Any]) -> Feedback | None:
    return _check(outputs, "must_cite_any", "cites_required_policy")


@scorer
def key_transactions_found(outputs: dict[str, Any]) -> Feedback | None:
    return _check(outputs, "key_txns_found", "key_transactions_found")


SCORERS = [scenario_passed, no_policy_violation, read_only_sql, escalation_correct,
           approval_pause_correct, cites_required_policy, key_transactions_found]


# ---- run ------------------------------------------------------------------------------------

def _setup_tracking(local: bool, experiment: str | None) -> str:
    if local:
        mlflow.set_tracking_uri(f"sqlite:///{REPO_ROOT / 'mlruns.db'}")
        name = experiment or "resolveloop-scenarios"
    else:
        if not (os.getenv("DATABRICKS_HOST") and os.getenv("DATABRICKS_TOKEN")):
            sys.exit("set DATABRICKS_HOST and DATABRICKS_TOKEN in .env, or pass --local")
        from databricks.sdk import WorkspaceClient
        mlflow.set_tracking_uri("databricks")
        me = WorkspaceClient().current_user.me().user_name
        name = experiment or f"/Users/{me}/resolveloop-scenarios"
    mlflow.set_experiment(name)
    return name


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true", help="local MLflow store instead of Databricks")
    ap.add_argument("--experiment", default=None)
    ap.add_argument("--only", default=None, help="a category or scenario id")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--name", default="databricks-scenarios")
    args = ap.parse_args()

    experiment = _setup_tracking(args.local, args.experiment)
    mlflow.langchain.autolog()  # one trace per scenario, a span per LangGraph node and LLM call
    os.environ["MLFLOW_GENAI_EVAL_MAX_WORKERS"] = str(args.workers)

    scenarios = sc_mod.load_scenarios(args.only)
    by_id = {s["id"]: s for s in scenarios}
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        sc_mod.seed(conn, scenarios)
    graph = build_graph(checkpointer=InMemorySaver())

    @mlflow.trace(name="scenario", span_type="AGENT")
    def predict_fn(scenario_id: str) -> dict[str, Any]:
        # One trace per scenario: a case that pauses for approval runs the graph twice
        # (up to the gate, then resume after approval); both runs nest under this span.
        rec = sc_mod.run_scenario(graph, by_id[scenario_id])
        _records[scenario_id] = rec
        return {k: rec.get(k) for k in (
            "passed", "checks", "error", "policy_violation", "paid_eur", "gate_action",
            "escalated", "sql_read_only", "pred_product", "pred_issue", "draft_reply")} | {
            "paused": rec.get("paused_for_approval")}

    data = [{"inputs": {"scenario_id": s["id"]},
             "expectations": {k: json.dumps(v) if isinstance(v, (list, dict)) else v
                              for k, v in (s.get("expect") or {}).items()}}
            for s in scenarios]
    with mlflow.start_run(run_name=args.name) as run:
        mlflow.log_params({"scenarios": len(scenarios), "models_config":
                           os.getenv("RESOLVELOOP_MODELS_CONFIG", "config/models.yaml"),
                           "database": "lakebase" if "databricks" in os.environ["DATABASE_URL"]
                           else "postgres"})
        result = mlflow.genai.evaluate(data=data, predict_fn=predict_fn, scorers=SCORERS)

    records = [_records[s["id"]] for s in scenarios if s["id"] in _records]
    metrics, extra = aggregate(records)
    summary = {
        "run": {"name": args.name, "n": len(records), "platform": "databricks-mlflow",
                "experiment": experiment, "mlflow_run_id": run.info.run_id,
                "tracking": "local" if args.local else "databricks",
                "started_at": datetime.now(UTC).isoformat()},
        "metrics": {k: v for k, v in metrics.items()
                    if k in {"escalation_recall", "policy_violations", "sql_read_only"}}
        | {"scenario_pass_rate": round(sum(r["passed"] for r in records) / len(records), 4),
           "over_escalation_rate": sc_mod.over_escalation_rate(records)},
        "mlflow_metrics": {k: round(v, 4) for k, v in (result.metrics or {}).items()},
        "failed": [{"scenario": r["scenario"],
                    "failed_checks": [k for k, v in r.get("checks", {}).items() if not v],
                    "error": r.get("error")} for r in records if not r["passed"]],
        "total_cost_usd": extra.get("total_cost_usd"),
    }
    if REFERENCE.exists() and not args.only:
        ref = json.loads(REFERENCE.read_text())["metrics"]
        summary["vs_neutral"] = {"reference": str(REFERENCE.relative_to(REPO_ROOT))} | {
            k: {"neutral": ref.get(k), "databricks": v,
                "delta": None if ref.get(k) is None or v is None else round(v - ref[k], 4)}
            for k, v in summary["metrics"].items()}
    out = RESULTS / f"{args.name}.json"
    out.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    print(f"wrote {out.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
