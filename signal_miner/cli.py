"""Signal miner CLI.

    uv run python -m signal_miner.cli all            # pull + extract + report
    uv run python -m signal_miner.cli all --no-llm   # counts + keyword tags only
"""

from __future__ import annotations

import argparse
import logging
from collections import Counter
from pathlib import Path

from signal_miner import extract as extractor
from signal_miner import matrix
from signal_miner.clean import strip_boilerplate
from signal_miner.feeds import amazon_jobs, greenhouse, lever, nvidia_manual, rss
from signal_miner.feeds.common import http_client, is_fde_title
from signal_miner.models import EnrichedListing, Listing, today_str

REPO = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = REPO / "docs" / "evidence"
log = logging.getLogger("signal_miner")


def pull_all() -> tuple[list[Listing], dict[str, int], list[rss.Post]]:
    """Return (FDE listings, total open jobs per company, recent posts)."""
    with http_client() as client:
        databricks = greenhouse.pull(client)
        palantir = lever.pull(client)
        aws = amazon_jobs.pull(client)  # already a title search; still filtered below
        posts = rss.pull(client)
    nvidia = nvidia_manual.pull()
    totals = {"Databricks": len(databricks), "Palantir": len(palantir)}
    everything = databricks + palantir + aws + nvidia
    # NVIDIA manual inputs include EU Solutions Architect roles on purpose (FDE roles are US-only).
    fde = [job for job in everything if is_fde_title(job.title) or job.source == "nvidia_manual"]
    fde = strip_boilerplate(fde)
    counts = Counter(job.company for job in fde)
    log.info("FDE listings: %s | totals: %s | posts: %d", dict(counts), totals, len(posts))
    return fde, totals, posts


def run(use_llm: bool) -> Path:
    fde, totals, posts = pull_all()
    enriched = extractor.extract(fde) if use_llm else [EnrichedListing(listing=job) for job in fde]
    rows = matrix.build(enriched, totals)
    day = today_str()
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    matrix.write_csv(enriched, EVIDENCE_DIR / "capability_matrix.csv")
    extractor.dump(enriched, EVIDENCE_DIR / "listings.jsonl")
    out = EVIDENCE_DIR / "evidence_table.md"
    out.write_text(matrix.evidence_markdown(rows, posts, day))
    print(out.read_text())
    return out


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(prog="signal_miner")
    ap.add_argument("command", choices=["all"])
    ap.add_argument("--no-llm", action="store_true", help="skip LLM extraction")
    args = ap.parse_args()
    run(use_llm=not args.no_llm)


if __name__ == "__main__":
    main()
