"""Judge calibration against human grades (eval plan: "Judges and calibration").

    # 1. Draw 50 judged replies (stratified by judge score) and write the grading sheet
    uv run python -m resolveloop.evals.calibrate sheet results/dev-w4-iter2.cases.jsonl
    # 2. A human fills evals/human_grades/claims.csv (Y/N per claim) and quality.csv (1-5)
    # 3. Agreement report; --rejudge re-runs the current rubrics on the stored judge inputs
    uv run python -m resolveloop.evals.calibrate report results/dev-w4-iter2.cases.jsonl --rejudge

Trust bar (agreed at Gate 1): Spearman >= 0.6 on reply quality and >= 85% agreement on
per-claim support (measured on the judge verdicts the sheet was built from; after a rubric
change, --rejudge reports reply-level agreement). The sheet holds complaint text and
replies, so it is gitignored; the committed CSVs hold case ids, claim numbers and grades.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from resolveloop.config import REPO_ROOT

GRADES = REPO_ROOT / "evals" / "human_grades"
SHEET = GRADES / "sheet.local.md"
CLAIMS_CSV = GRADES / "claims.csv"
QUALITY_CSV = GRADES / "quality.csv"
RESULT = REPO_ROOT / "results" / "calibration.json"
TRUST = {"quality_spearman": 0.6, "claim_agreement": 0.85, "claim_kappa": 0.4}
# claim_kappa added in Week 4: with ~95% of claims supported, a judge that always says
# "supported" scores ~0.95 raw agreement, so raw agreement alone cannot show a useful judge.


def load_cases(path: Path) -> dict[str, dict[str, Any]]:
    rows = [json.loads(line) for line in path.open()]
    return {r["case_id"]: r for r in rows if r.get("judge_input")}


def sample(cases: dict[str, dict[str, Any]], n: int = 50) -> list[str]:
    """Stratified by judge groundedness so the sample covers good, middling and bad replies;
    deterministic (hash order) so the same run always gives the same sheet."""
    ids = sorted(cases, key=lambda c: (cases[c].get("groundedness", 0),
                                       hashlib.sha256(c.encode()).hexdigest()))
    if len(ids) <= n:
        return ids
    step = len(ids) / n
    return [ids[int(i * step)] for i in range(n)]


def write_sheet(cases: dict[str, dict[str, Any]], ids: list[str]) -> None:
    GRADES.mkdir(parents=True, exist_ok=True)
    parts = ["# Judge calibration sheet (local only: contains complaint text)\n",
             "Grade each claim Y (supported by the records, the policy passages, the deadline "
             "or gate outcome, or the customer's own words) or N, in claims.csv. Give each reply "
             "a 1-5 quality score in quality.csv using evals/judges/quality.md. Grade before "
             "looking at the judge's verdicts (kept out of this sheet on purpose).\n"]
    for k, cid in enumerate(ids, 1):
        r = cases[cid]
        parts.append(f"\n---\n\n## {k}. {cid}\n\n{r['judge_input']}\n\n**Claims to grade:**\n")
        parts += [f"{j}. {c['claim']}" for j, c in enumerate(r.get("claims", []), 1)]
    SHEET.write_text("\n".join(parts) + "\n")
    with CLAIMS_CSV.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "claim_no", "human_supported", "grader"])
        for cid in ids:
            for j, _ in enumerate(cases[cid].get("claims", []), 1):
                w.writerow([cid, j, "", ""])
    with QUALITY_CSV.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "human_quality", "grader"])
        for cid in ids:
            w.writerow([cid, "", ""])


# ---------------------------------------------------------------- statistics (no scipy)


def _ranks(xs: list[float]) -> list[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(a: list[float], b: list[float]) -> float | None:
    if len(a) < 3:
        return None
    ra, rb = _ranks(a), _ranks(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb, strict=True))
    va = sum((x - ma) ** 2 for x in ra) ** 0.5
    vb = sum((y - mb) ** 2 for y in rb) ** 0.5
    return round(cov / (va * vb), 4) if va and vb else None


def _yes(v: str) -> bool | None:
    v = (v or "").strip().lower()
    return True if v in {"y", "yes", "1", "true"} else False if v in {"n", "no", "0", "false"} \
        else None


def cohen_kappa(agree: int, n: int, a_no: int, b_no: int) -> float | None:
    """Agreement corrected for chance, for two raters giving yes/no labels."""
    if not n:
        return None
    po = agree / n
    pa, pb = a_no / n, b_no / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return round((po - pe) / (1 - pe), 4) if pe < 1 else None


def _human_claims() -> list[dict[str, str]]:
    return [r for r in csv.DictReader(CLAIMS_CSV.open()) if _yes(r["human_supported"]) is not None]


def _human_quality() -> dict[str, float]:
    return {r["case_id"]: float(r["human_quality"]) for r in csv.DictReader(QUALITY_CSV.open())
            if (r["human_quality"] or "").strip()}


def claim_agreement(cases: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Per-claim agreement with the judge verdicts the sheet was built from."""
    agree = judged = both_unsupported = 0
    human_unsupported = judge_unsupported = 0
    for r in _human_claims():
        jc = cases.get(r["case_id"], {}).get("claims", [])
        k = int(r["claim_no"]) - 1
        if k >= len(jc):
            continue
        human, judge = _yes(r["human_supported"]), jc[k]["supported"]
        judged += 1
        agree += human == judge
        human_unsupported += not human
        judge_unsupported += not judge
        both_unsupported += (not human) and (not judge)
    return {"n_claims": judged,
            "claim_agreement": round(agree / judged, 4) if judged else None,
            "claim_kappa": cohen_kappa(agree, judged, human_unsupported, judge_unsupported),
            "unsupported_recall": round(both_unsupported / human_unsupported, 4)
            if human_unsupported else None}


def reply_agreement(cases: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Reply-level: human share of supported claims vs judge groundedness, and quality."""
    per: dict[str, list[bool]] = {}
    for r in _human_claims():
        per.setdefault(r["case_id"], []).append(bool(_yes(r["human_supported"])))
    g = [(sum(v) / len(v), cases[c]["groundedness"]) for c, v in per.items() if c in cases]
    q = [(h, cases[c]["reply_quality"]) for c, h in _human_quality().items() if c in cases]
    return {
        "n_replies": len(q),
        "quality_spearman": spearman([h for h, _ in q], [j for _, j in q]),
        "quality_mean_abs_diff": round(sum(abs(h - j) for h, j in q) / len(q), 3) if q else None,
        "groundedness_spearman": spearman([h for h, _ in g], [j for _, j in g]),
        "groundedness_mean_abs_diff": round(sum(abs(h - j) for h, j in g) / len(g), 3)
        if g else None,
    }


def _trusted(r: dict[str, Any]) -> dict[str, bool]:
    return {k: (r.get(k) is not None and r[k] >= v) for k, v in TRUST.items()}


def rejudge(cases: dict[str, dict[str, Any]], ids: list[str]) -> float:
    """Re-run the current rubrics on the stored judge inputs. Claims are re-split by the new
    run, so after a re-judge only reply-level agreement is comparable."""
    from resolveloop.evals import judges

    cost = 0.0
    for cid in ids:
        out = judges.judge_body(cases[cid]["judge_input"])
        cases[cid].update(out)
        cost += out["judge_cost_usd"]
    return round(cost, 4)


def main() -> None:
    ap = argparse.ArgumentParser(prog="resolveloop.evals.calibrate")
    ap.add_argument("command", choices=["sheet", "report"])
    ap.add_argument("cases", help="a results/<run>.cases.jsonl written with judges on")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--rejudge", action="store_true")
    args = ap.parse_args()
    cases = load_cases(Path(args.cases))
    if not cases:
        sys.exit("no judged cases with stored judge inputs in that file")
    if args.command == "sheet":
        ids = sample(cases, args.n)
        write_sheet(cases, ids)
        print(f"wrote {SHEET.relative_to(REPO_ROOT)} ({len(ids)} replies), "
              f"{CLAIMS_CSV.relative_to(REPO_ROOT)}, {QUALITY_CSV.relative_to(REPO_ROOT)}")
        return
    ids = [r["case_id"] for r in csv.DictReader(QUALITY_CSV.open())]
    report: dict[str, Any] = {"source": args.cases, "as_graded": claim_agreement(cases)
                              | reply_agreement(cases)}
    report["as_graded"]["trusted"] = _trusted(report["as_graded"])
    if args.rejudge:
        cost = rejudge(cases, ids)
        report["rejudged"] = reply_agreement(cases) | {"cost_usd": cost}
    RESULT.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    main()
