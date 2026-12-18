"""Compare a candidate run with a reference run (usually main) and enforce the bar.

    uv run python -m resolveloop.evals.compare results/candidate.json results/main.json
    uv run python -m resolveloop.evals.compare results/baseline.json        # bar only
    uv run python -m resolveloop.evals.compare results/ci.json,results/scenarios.json \
        results/main.json                                                    # merged (CI)

Prints a markdown table (used as the PR comment in CI) and exits 1 if the gate fails.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from resolveloop.evals.bar import check, load_bar


def _fmt(v: float | None) -> str:
    return "n/a" if v is None else f"{v:g}"


def table(candidate: dict, reference: dict | None, findings) -> str:
    bar = load_bar()
    bad = {f.metric: f for f in findings}
    lines = ["| Metric | Bar | Reference | Candidate | Status |", "|---|---|---|---|---|"]
    for name, m in bar.metrics.items():
        limit = f"≥ {m.min:g}" if m.min is not None else f"≤ {m.max:g}" if m.max is not None \
            else "from baseline"
        ref = reference.get(name) if reference else None
        cand = candidate.get(name)
        f = bad.get(name)
        status = "✅" if not f else {"below_bar": "❌ below bar", "regression": "❌ regression",
                                     "missing": "⚠️ not measured"}[f.kind]
        lines.append(f"| {m.label} | {limit} | {_fmt(ref)} | {_fmt(cand)} | {status} |")
    return "\n".join(lines)


def merge(paths: list[str]) -> dict[str, float]:
    """Merge metrics from several runs: violations are summed, other metrics first-wins.

    Golden runs supply accuracy, SQL, judges, latency and cost; the scenario run supplies
    escalation recall and adds its own policy violations.
    """
    out: dict[str, float] = {}
    for p in paths:
        metrics = json.loads(Path(p).read_text())["metrics"]
        for k, v in metrics.items():
            if k == "policy_violations":
                out[k] = out.get(k, 0) + v
            elif k == "sql_read_only":
                out[k] = min(out.get(k, 1.0), v)
            else:
                out.setdefault(k, v)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(prog="resolveloop.evals.compare")
    ap.add_argument("candidate")
    ap.add_argument("reference", nargs="?")
    ap.add_argument("--allow-missing", action="store_true",
                    help="don't fail on metrics this run did not measure")
    args = ap.parse_args()
    cand = merge(args.candidate.split(","))
    ref = merge(args.reference.split(",")) if args.reference else None
    findings = check(cand, ref, require_all=not args.allow_missing)
    print(table(cand, ref, findings))
    blocking = [f for f in findings if f.kind != "missing" or not args.allow_missing]
    if blocking:
        print(f"\n**Gate: FAIL** ({len(blocking)} finding(s))")
        sys.exit(1)
    print("\n**Gate: PASS**")


if __name__ == "__main__":
    main()
