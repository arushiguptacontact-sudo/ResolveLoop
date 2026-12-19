"""Build the supervised fine-tuning set for the small triage model (Week 5, ADR 0006).

    uv run python -m resolveloop.distill.build_dataset --per-product 660 --workers 8

Targets:
- product and issue come from the CFPB labels (free ground truth, the same convention the
  golden set is scored against);
- flags, urgency and summary come from the teacher (the current triage model), because CFPB
  has no labels for them and the agent's escalation rule (D3) depends on the flags.

Leakage: rows are drawn from the training pool, and any complaint ID in the golden set
(CI or holdout) or the discovery sample is refused, checked again here, not assumed.

Outputs (narratives are public CFPB text but are never committed):
- data/distill/train.jsonl, data/distill/val.jsonl  chat-format SFT rows (gitignored)
- data/distill/manifest.jsonl  IDs, split and target labels only (committed)
- data/distill/stats.json  sizes, teacher-vs-CFPB agreement, cost (committed)
"""

from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from resolveloop import llm
from resolveloop.agent.prompts import TRIAGE_SYSTEM, complaint_block
from resolveloop.agent.schemas import TriageOutput
from resolveloop.config import REPO_ROOT
from resolveloop.datasets.cfpb import Complaint, stratified_sample

POOL = REPO_ROOT / "data" / "cfpb" / "processed" / "train_pool.jsonl"
DISCOVERY = REPO_ROOT / "data" / "cfpb" / "processed" / "discovery_sample.jsonl"
MANIFEST_GOLDEN = REPO_ROOT / "evals" / "datasets" / "golden.manifest.jsonl"
OUT = REPO_ROOT / "data" / "distill"
SEED = 20261220
VAL_FRAC = 0.1


def golden_ids() -> set[str]:
    return {json.loads(line)["complaint_id"] for line in MANIFEST_GOLDEN.open()}


def discovery_ids() -> set[str]:
    if not DISCOVERY.exists():
        return set()
    return {json.loads(line)["complaint_id"] for line in DISCOVERY.open()}


def excluded_ids() -> set[str]:
    return golden_ids() | discovery_ids()


def load_pool() -> list[Complaint]:
    """The training pool minus anything evaluated or read during discovery.

    Golden overlap would contaminate every eval number, so it is a hard error. The 80
    discovery complaints sit inside the pool (sample.py draws them from it) and are only
    filtered out: they are not an eval set, but they were read by hand while writing the
    discovery docs and policies, so they are kept out of training too."""
    pool = [Complaint.model_validate_json(line) for line in POOL.open()]
    gold = golden_ids()
    assert not any(c.complaint_id in gold for c in pool), "training pool overlaps the golden set"
    banned = discovery_ids()
    return [c for c in pool if c.complaint_id not in banned]


def target(c: Complaint, teacher: TriageOutput) -> dict[str, Any]:
    """The JSON the small model learns to emit: CFPB labels + teacher flags/urgency/summary."""
    return {"product": c.product_eu, "issue": c.issue_eu, "flags": teacher.flags,
            "urgency": teacher.urgency, "summary": teacher.summary}


def sft_row(c: Complaint, tgt: dict[str, Any]) -> dict[str, Any]:
    """Chat format, with the exact system prompt the agent sends at inference time."""
    return {"messages": [
        {"role": "system", "content": TRIAGE_SYSTEM},
        {"role": "user", "content": complaint_block(c.narrative)},
        {"role": "assistant", "content": json.dumps(tgt, ensure_ascii=False)},
    ]}


def split_of(complaint_id: str) -> str:
    h = int(hashlib.sha256(f"{SEED}:{complaint_id}".encode()).hexdigest(), 16)
    return "val" if (h % 1000) < VAL_FRAC * 1000 else "train"


def label_one(c: Complaint) -> dict[str, Any]:
    try:
        teacher, usage = llm.structured("triage", TriageOutput, [
            ("system", TRIAGE_SYSTEM), ("human", complaint_block(c.narrative))])
    except Exception as e:  # one bad row must not sink the build
        return {"complaint_id": c.complaint_id, "error": f"{type(e).__name__}: {e}"}
    return {"complaint_id": c.complaint_id, "teacher": teacher.model_dump(),
            "cost_usd": usage.cost_usd}


def main() -> None:
    ap = argparse.ArgumentParser(prog="resolveloop.distill.build_dataset")
    ap.add_argument("--per-product", type=int, default=660)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--max-cost-usd", type=float, default=2.0)
    args = ap.parse_args()

    sample = stratified_sample(load_pool(), args.per_product, SEED, min_per_issue=5)
    by_id = {c.complaint_id: c for c in sample}
    OUT.mkdir(parents=True, exist_ok=True)
    cache = OUT / "teacher.cache.jsonl"  # gitignored; lets a stopped build resume for free
    done = {}
    if cache.exists():
        done = {r["complaint_id"]: r for r in map(json.loads, cache.open()) if "teacher" in r}
    todo = [c for c in sample if c.complaint_id not in done]
    spent = sum(r.get("cost_usd", 0) for r in done.values())
    print(f"{len(sample)} sampled, {len(done)} cached, {len(todo)} to label (${spent:.3f} so far)")

    with cache.open("a") as f, ThreadPoolExecutor(max_workers=args.workers) as pool:
        for rec in pool.map(label_one, todo):
            f.write(json.dumps(rec) + "\n")
            f.flush()
            if "teacher" in rec:
                done[rec["complaint_id"]] = rec
                spent += rec.get("cost_usd", 0)
            if spent > args.max_cost_usd:
                print(f"stopping: spend ${spent:.3f} passed --max-cost-usd")
                break

    rows = {"train": [], "val": []}
    manifest, agree_p, agree_i, flagged = [], 0, 0, 0
    for cid, rec in done.items():
        c, t = by_id.get(cid), TriageOutput.model_validate(rec["teacher"])
        if c is None:
            continue
        tgt, split = target(c, t), split_of(cid)
        rows[split].append(sft_row(c, tgt))
        manifest.append({"complaint_id": cid, "split": split, **{k: tgt[k] for k in
                                                                 ("product", "issue", "flags",
                                                                  "urgency")}})
        agree_p += t.product == c.product_eu
        agree_i += t.issue == c.issue_eu
        flagged += bool(t.flags)
    for split, rs in rows.items():
        with (OUT / f"{split}.jsonl").open("w") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rs)
    with (OUT / "manifest.jsonl").open("w") as f:
        ordered = sorted(manifest, key=lambda m: m["complaint_id"])
        f.writelines(json.dumps(m) + "\n" for m in ordered)
    n = len(manifest)
    stats = {"sampled": len(sample), "labelled": n, "train": len(rows["train"]),
             "val": len(rows["val"]), "teacher_cost_usd": round(spent, 4),
             "teacher_model": llm.chat_model_kwargs("triage")["model"],
             "teacher_vs_cfpb": {"product": round(agree_p / n, 4) if n else None,
                                 "issue": round(agree_i / n, 4) if n else None},
             "flagged_share": round(flagged / n, 4) if n else None}
    (OUT / "stats.json").write_text(json.dumps(stats, indent=2) + "\n")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
