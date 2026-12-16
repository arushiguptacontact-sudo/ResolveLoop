"""Remove company boilerplate before tagging or extraction.

Every Databricks listing, for example, carries an "About Databricks" paragraph
naming Agent Bricks, which would make 100% of listings look "agentic". Lines
that repeat across most of one company's listings are boilerplate, not
requirements, so they are dropped.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from signal_miner.models import Listing

MIN_LISTINGS = 5  # below this, frequency can't tell boilerplate from a shared requirement
THRESHOLD = 0.6  # a line in >=60% of a company's listings is boilerplate
MIN_LINE_CHARS = 40  # short lines ("What we look for:") are harmless headings


def _lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def strip_boilerplate(listings: list[Listing]) -> list[Listing]:
    by_company: dict[str, list[Listing]] = defaultdict(list)
    for job in listings:
        by_company[job.company].append(job)

    out: list[Listing] = []
    for jobs in by_company.values():
        if len(jobs) < MIN_LISTINGS:
            out.extend(jobs)
            continue
        freq = Counter(ln for job in jobs for ln in set(_lines(job.description)))
        cutoff = THRESHOLD * len(jobs)
        boiler = {ln for ln, n in freq.items() if n >= cutoff and len(ln) >= MIN_LINE_CHARS}
        for job in jobs:
            kept = "\n".join(ln for ln in _lines(job.description) if ln not in boiler)
            out.append(job.model_copy(update={"description": kept}))
    return out
