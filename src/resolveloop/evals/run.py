"""Run the agent over a dataset and score it against the bar.

    uv run python -m resolveloop.evals.run --split ci --name baseline            # gates
    uv run python -m resolveloop.evals.run --split dev --no-judges --name iter-3 # iteration
    uv run python -m resolveloop.evals.run --split ci --max-cost-usd 5           # spend cap

Splits: ci (240), holdout (60, gates only), dev (fixed 60-case slice of ci, 12 per product,
for cheap iteration; ADR 0010), all.

Writes:
  results/<name>.json          aggregate metrics + run metadata (committed)
  results/<name>.cases.jsonl   per-case records incl. draft text (git-ignored: may echo
                               complaint content)

Approvals: when a case pauses for approval, the harness approves it as "eval-harness" so the
reply can be scored. Policy violations therefore measure the gate itself.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psycopg
from langgraph.checkpoint.memory import InMemorySaver

from resolveloop import ledger
from resolveloop.agent.graph import build_graph, paused, resume, run_case
from resolveloop.cases import load_case
from resolveloop.config import REPO_ROOT, models_config
from resolveloop.datasets.cfpb import ManifestRow
from resolveloop.evals import judges
from resolveloop.evals.bar import check, load_bar
from resolveloop.evals.metrics import USD_TO_EUR, aggregate, score_case
from resolveloop.tracing import setup_tracing

MANIFEST = REPO_ROOT / "evals" / "datasets" / "golden.manifest.jsonl"
RESULTS = REPO_ROOT / "results"


DEV_PER_PRODUCT = 12
ERROR_COST_ESTIMATE_USD = 0.02
FAIL_FAST_N = 5  # stop when the first N cases share one error (a broken config or key)


def load_split(split: str) -> list[ManifestRow]:
    rows = [ManifestRow.model_validate_json(line) for line in MANIFEST.open()]
    if split == "all":
        return rows
    if split == "dev":
        # Fixed, stratified 60-case slice of the CI split: same cases on every run.
        ci = sorted((r for r in rows if r.split == "ci"),
                    key=lambda r: hashlib.sha256(r.complaint_id.encode()).hexdigest())
        out, per = [], {}
        for r in ci:
            if per.get(r.product_eu, 0) < DEV_PER_PRODUCT:
                per[r.product_eu] = per.get(r.product_eu, 0) + 1
                out.append(r)
        return out
    return [r for r in rows if r.split == split]


def _expected(case_ids: list[str]) -> dict[str, dict]:
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        rows = c.execute("SELECT case_id, expected FROM cases WHERE case_id = ANY(%s)",
                         (case_ids,)).fetchall()
    return dict(rows)


def run_one(graph, row: ManifestRow, expected: dict | None, use_judges: bool) -> dict[str, Any]:
    case_id = f"case-{row.complaint_id}"
    t0 = time.perf_counter()
    try:
        state = load_case(case_id)
        result = run_case(state, graph=graph)
        pause = paused(result)
        if pause:
            result = resume(graph, pause["thread_id"], case_id, "approved", "eval-harness",
                            "auto-approved by the eval harness")
        rec = score_case(result, row.model_dump(), expected)
        rec["split"] = row.split
        rec["paused_for_approval"] = bool(pause)
        if use_judges:
            rec |= judges.judge(result | {"narrative": state["narrative"]})
            rec["cost_usd"] = round(rec["cost_usd"] + rec.get("judge_cost_usd", 0), 6)
        rec["draft_reply"] = (result.get("draft") or {}).get("reply")
    except Exception as e:  # one failing case must not sink the run
        rec = {"case_id": case_id, "split": row.split, "error": f"{type(e).__name__}: {e}"}
        rec["policy_violation"] = isinstance(e, ledger.UnapprovedPayment)
    rec["wall_seconds"] = round(time.perf_counter() - t0, 2)
    return rec


def _git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT,
                                       text=True).strip()
    except Exception:
        return "unknown"


def main() -> None:
    ap = argparse.ArgumentParser(prog="resolveloop.evals.run")
    ap.add_argument("--split", default="ci", choices=["ci", "holdout", "dev", "all"])
    ap.add_argument("--max-cost-usd", type=float, default=float(os.getenv("EVAL_MAX_COST_USD",
                                                                            "8")),
                    help="stop starting new cases once measured spend reaches this")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--no-judges", action="store_true")
    ap.add_argument("--name", default=None)
    args = ap.parse_args()

    traced = setup_tracing(project_name=os.getenv("ARIZE_EVAL_PROJECT", "resolveloop-evals"))
    rows = load_split(args.split)
    if args.limit:
        rows = rows[: args.limit]
    expected = _expected([f"case-{r.complaint_id}" for r in rows])
    graph = build_graph(checkpointer=InMemorySaver())
    started = datetime.now(UTC)

    records: list[dict[str, Any]] = []
    spent, stopped = 0.0, False
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = iter(rows)
        futures = {}
        for _ in range(args.workers):  # keep at most `workers` cases in flight
            r = next(pending, None)
            if r:
                futures[pool.submit(run_one, graph, r, expected.get(f"case-{r.complaint_id}"),
                                    not args.no_judges)] = r
        while futures:
            done = next(as_completed(futures))
            futures.pop(done)
            rec = done.result()
            records.append(rec)
            if len(records) == FAIL_FAST_N and all(r.get("error") for r in records) \
                    and len({r["error"][:80] for r in records}) == 1:
                # Same error on every early case = configuration problem, not a case problem.
                raise SystemExit(f"stopping: the first {FAIL_FAST_N} cases all failed with: "
                                 f"{records[0]['error'][:200]}")
            # Errored cases lose their usage data; count them conservatively.
            spent += rec.get("cost_usd", ERROR_COST_ESTIMATE_USD)
            if len(records) % 10 == 0:
                print(f"  {len(records)}/{len(rows)} cases, ${spent:.3f} spent", flush=True)
            if spent >= args.max_cost_usd:
                stopped = True
                continue
            r = next(pending, None)
            if r:
                futures[pool.submit(run_one, graph, r, expected.get(f"case-{r.complaint_id}"),
                                    not args.no_judges)] = r
    if stopped:
        print(f"  stopped early: spend ${spent:.3f} reached --max-cost-usd {args.max_cost_usd}")

    metrics, extra = aggregate(records)
    cfg_now = models_config()
    if cfg_now.gpu_cost and records:
        # The GPU is billed for the whole run, whatever share of it triage used: charge
        # instance-hours x price to the cases (conservative; ADR 0006).
        wall = (datetime.now(UTC) - started).total_seconds()
        gpu_usd = cfg_now.gpu_cost.usd_per_hour * wall / 3600
        extra |= {"gpu_wall_seconds": round(wall, 1), "gpu_cost_usd": round(gpu_usd, 4),
                  "gpu_usd_per_hour": cfg_now.gpu_cost.usd_per_hour}
        if "cost_per_case_eur" in metrics:
            metrics["cost_per_case_eur"] = round(
                metrics["cost_per_case_eur"] + gpu_usd / len(records) * USD_TO_EUR, 6)
    name = args.name or f"{args.split}-{started:%Y%m%d-%H%M}"
    RESULTS.mkdir(exist_ok=True)
    cfg = models_config()
    summary = {
        "run": {"name": name, "split": args.split, "n": len(records), "planned": len(rows),
                "stopped_early_on_budget": stopped, "spend_usd": round(spent, 4),
                "profile": os.getenv("RESOLVELOOP_MODELS_CONFIG", "config/models.yaml"),
                "git_sha": _git_sha(),
                "started_at": started.isoformat(), "judges": not args.no_judges,
                "traced": traced,
                "models": {k: v.model for k, v in cfg.nodes.items()}},
        "metrics": metrics,
        "extra": extra,
        "bar_findings": [f.__dict__ for f in check(metrics, bar=load_bar(), require_all=False)],
    }
    (RESULTS / f"{name}.json").write_text(json.dumps(summary, indent=2) + "\n")
    with (RESULTS / f"{name}.cases.jsonl").open("w") as fh:
        for r in sorted(records, key=lambda r: r["case_id"]):
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(json.dumps({"metrics": metrics, "errors": extra["n_errors"],
                      "below_bar": summary["bar_findings"]}, indent=2))
    print(f"wrote {Path('results') / (name + '.json')}")


if __name__ == "__main__":
    main()
