"""LLM extraction: listing text -> ListingCapabilities (structured output).

Results are cached by content hash so weekly reruns only pay for new or
changed listings. Only public job-listing text is ever sent here: never
complaint narratives.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from signal_miner.feeds.common import DATA_DIR
from signal_miner.models import EnrichedListing, Listing, ListingCapabilities

log = logging.getLogger(__name__)
CACHE_DIR = DATA_DIR / "cache" / "extract"
MAX_CHARS = 12_000

SYSTEM = (
    "You extract structured facts from a public job listing. Record only what the listing "
    "states; do not infer skills it does not mention. Use short canonical tags "
    "(e.g. 'RAG', 'Text2SQL', 'evaluation', 'guardrails', 'CI/CD', 'fine-tuning', 'LoRA')."
)


def _cache_path(listing: Listing) -> Path:
    return CACHE_DIR / f"{listing.content_hash}.json"


def _cached(listing: Listing) -> ListingCapabilities | None:
    p = _cache_path(listing)
    if p.exists():
        return ListingCapabilities.model_validate_json(p.read_text())
    return None


def _prompt(listing: Listing) -> list[tuple[str, str]]:
    body = listing.description[:MAX_CHARS]
    return [
        ("system", SYSTEM),
        ("human", f"Company: {listing.company}\nTitle: {listing.title}\n"
                  f"Location: {listing.location}\n\n{body}"),
    ]


def extract(listings: list[Listing], max_concurrency: int = 8) -> list[EnrichedListing]:
    """Enrich listings, calling the LLM only for cache misses."""
    todo = [job for job in listings if _cached(job) is None]
    if todo:
        from resolveloop.llm import get_chat_model

        llm = get_chat_model("signal_miner").with_structured_output(
            ListingCapabilities, method="json_schema"
        )
        log.info("Extracting %d listings (%d cached)", len(todo), len(listings) - len(todo))
        results = llm.batch(
            [_prompt(job) for job in todo],
            config={"max_concurrency": max_concurrency},
            return_exceptions=True,
        )
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        for listing, res in zip(todo, results, strict=True):
            if isinstance(res, Exception):
                log.warning("Extraction failed for %s: %s", listing.key, res)
                continue
            _cache_path(listing).write_text(res.model_dump_json())

    return [EnrichedListing(listing=job, capabilities=_cached(job)) for job in listings]


def dump(enriched: list[EnrichedListing], path: Path) -> None:
    """Write listing metadata + capabilities (no full descriptions) as JSONL."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        for e in enriched:
            row = e.listing.model_dump(mode="json", exclude={"description"})
            row["capabilities"] = e.capabilities.model_dump() if e.capabilities else None
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
