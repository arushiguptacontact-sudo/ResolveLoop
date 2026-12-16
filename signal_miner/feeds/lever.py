"""Palantir postings via the public Lever Postings API (baseline/control set)."""

from __future__ import annotations

from datetime import UTC, datetime

import httpx

from signal_miner.feeds.common import (
    FeedSchemaError,
    country_from_location,
    fetch_json,
    save_raw,
)
from signal_miner.models import Listing

URL = "https://api.lever.co/v0/postings/{site}"


def parse(payload: list, company: str) -> list[Listing]:
    if not isinstance(payload, list):
        raise FeedSchemaError("Lever: expected a JSON list of postings")
    out = []
    for p in payload:
        try:
            location = (p.get("categories") or {}).get("location", "") or ""
            text = "\n\n".join(
                s for s in (p.get("descriptionPlain"), p.get("additionalPlain")) if s
            )
            for lst in p.get("lists") or []:
                text += f"\n\n{lst.get('text', '')}\n{lst.get('content', '')}"
            created = p.get("createdAt")
            out.append(
                Listing(
                    source="lever",
                    company=company,
                    external_id=p["id"],
                    title=p["text"].strip(),
                    location=location,
                    country=(p.get("country") or country_from_location(location)).upper(),
                    url=p["hostedUrl"],
                    posted=datetime.fromtimestamp(created / 1000, UTC).date() if created else None,
                    description=text.strip(),
                )
            )
        except KeyError as e:
            raise FeedSchemaError(f"Lever posting missing field {e}") from e
    return out


def pull(client: httpx.Client, site: str = "palantir", company: str = "Palantir",
         archive: bool = True) -> list[Listing]:
    payload = fetch_json(client, URL.format(site=site), params={"mode": "json"})
    if archive:
        save_raw(f"lever_{site}", payload)
    return parse(payload, company)
