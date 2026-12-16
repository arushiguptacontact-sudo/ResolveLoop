"""Build Ferrow Bank datasets from the CFPB narratives archive.

    uv run python data/cfpb/sample.py build        # sample + write manifests and local files
    uv run python data/cfpb/sample.py materialise  # rebuild golden/holdout text from the manifest

Committed (no narratives):
    evals/datasets/golden.manifest.jsonl   complaint IDs, labels, split (ci | holdout)
    data/cfpb/stats.json                   label counts for the data card
Local only (git-ignored, contain narratives):
    evals/datasets/golden.jsonl            CI split, used by the eval gate
    evals/datasets/holdout.jsonl           20% holdout, never used in CI
    data/cfpb/processed/discovery_sample.jsonl   80 cases read during discovery
    data/cfpb/processed/train_pool.jsonl         everything else (week 5 distillation)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from resolveloop.config import REPO_ROOT
from resolveloop.datasets.cfpb import (
    Complaint,
    ManifestRow,
    Taxonomy,
    iter_complaints,
    label_counts,
    split_holdout,
    stratified_sample,
)

GOLDEN_PER_PRODUCT = 60  # 5 products x 60 = 300
DISCOVERY_PER_PRODUCT = 16  # 80 cases to read in discovery
HOLDOUT_FRAC = 0.2
SEED = 20261217

DATASETS = REPO_ROOT / "evals" / "datasets"
PROCESSED = REPO_ROOT / "data" / "cfpb" / "processed"
MANIFEST = DATASETS / "golden.manifest.jsonl"
STATS = REPO_ROOT / "data" / "cfpb" / "stats.json"


def _write_jsonl(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for r in rows:
            f.write(r.model_dump_json() + "\n")


def build() -> None:
    tax = Taxonomy()
    pool = list(iter_complaints(tax))
    print(f"mapped pool: {len(pool)} complaints")

    golden = stratified_sample(pool, GOLDEN_PER_PRODUCT, SEED)
    golden_ids = {c.complaint_id for c in golden}
    rest = [c for c in pool if c.complaint_id not in golden_ids]
    discovery = stratified_sample(rest, DISCOVERY_PER_PRODUCT, SEED + 1, min_per_issue=1)
    split = split_holdout(golden, HOLDOUT_FRAC, SEED + 2)

    manifest = [
        ManifestRow(complaint_id=c.complaint_id, split=split[c.complaint_id],
                    product_eu=c.product_eu, issue_eu=c.issue_eu, cfpb_product=c.cfpb_product,
                    cfpb_issue=c.cfpb_issue, company_response=c.company_response)
        for c in sorted(golden, key=lambda c: (c.product_eu, c.issue_eu, c.complaint_id))
    ]
    _write_jsonl(MANIFEST, manifest)
    _write_golden_files(golden, split)
    _write_jsonl(PROCESSED / "discovery_sample.jsonl", discovery)
    _write_jsonl(PROCESSED / "train_pool.jsonl", rest)

    stats = {
        "source": "CFPB Consumer Complaint Database narratives archive, exports 15-21 "
                  "(complaints received Jan-Aug 2026)",
        "seed": SEED,
        "pool_size": len(pool),
        "golden_size": len(golden),
        "holdout_size": sum(v == "holdout" for v in split.values()),
        "pool_labels": label_counts(pool),
        "golden_labels": label_counts(golden),
        "pool_company_response": _count(c.company_response for c in pool),
    }
    STATS.write_text(json.dumps(stats, indent=2) + "\n")
    print(json.dumps({k: v for k, v in stats.items() if not k.endswith("labels")}, indent=2))


def _count(values) -> dict[str, int]:
    from collections import Counter

    return dict(Counter(values).most_common())


def _write_golden_files(golden: list[Complaint], split: dict[str, str]) -> None:
    _write_jsonl(DATASETS / "golden.jsonl",
                 [c for c in golden if split[c.complaint_id] == "ci"])
    _write_jsonl(DATASETS / "holdout.jsonl",
                 [c for c in golden if split[c.complaint_id] == "holdout"])


def materialise() -> None:
    """Rebuild golden.jsonl / holdout.jsonl from the committed manifest + local archive."""
    manifest = {r.complaint_id: r for r in
                (ManifestRow.model_validate_json(line) for line in MANIFEST.open())}
    found = [c for c in iter_complaints(Taxonomy()) if c.complaint_id in manifest]
    missing = set(manifest) - {c.complaint_id for c in found}
    if missing:
        raise SystemExit(f"{len(missing)} manifest IDs not found in local archive")
    _write_golden_files(found, {k: v.split for k, v in manifest.items()})
    print(f"materialised {len(found)} golden complaints")


if __name__ == "__main__":
    {"build": build, "materialise": materialise}[sys.argv[1] if len(sys.argv) > 1 else "build"]()
