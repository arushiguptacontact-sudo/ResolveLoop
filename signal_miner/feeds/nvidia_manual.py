"""NVIDIA listings, captured by hand.

NVIDIA's Workday feed refused automated requests (HTTP 429), so listings are
saved manually, within the site's terms, as markdown files with YAML front
matter under signal_miner/data/manual/nvidia/:

    ---
    id: JR2001234
    title: Senior Forward Deployed Engineer, Open Models
    location: Santa Clara, CA, United States
    url: https://nvidia.wd5.myworkdayjobs.com/...
    posted: 2026-11-20
    status: open        # or closed
    ---
    <listing text pasted here>
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml

from signal_miner.feeds.common import DATA_DIR, FeedSchemaError, country_from_location
from signal_miner.models import Listing

MANUAL_DIR = DATA_DIR / "manual" / "nvidia"


def parse_file(path: Path, company: str = "NVIDIA") -> Listing:
    raw = path.read_text()
    if not raw.startswith("---"):
        raise FeedSchemaError(f"{path.name}: missing YAML front matter")
    _, front, body = raw.split("---", 2)
    meta = yaml.safe_load(front) or {}
    for field in ("id", "title", "location", "url"):
        if field not in meta:
            raise FeedSchemaError(f"{path.name}: front matter missing '{field}'")
    posted = meta.get("posted")
    return Listing(
        source="nvidia_manual",
        company=company,
        external_id=str(meta["id"]),
        title=str(meta["title"]).strip(),
        location=str(meta["location"]),
        country=str(meta.get("country") or country_from_location(str(meta["location"]))),
        url=str(meta["url"]),
        posted=posted if isinstance(posted, date) else None,
        description=body.strip(),
    )


def pull(directory: Path = MANUAL_DIR) -> list[Listing]:
    if not directory.exists():
        return []
    return [parse_file(p) for p in sorted(directory.glob("*.md")) if p.name != "README.md"]
