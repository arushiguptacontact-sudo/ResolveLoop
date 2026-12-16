"""Databricks job board via the public Greenhouse Job Board API."""

from __future__ import annotations

from datetime import datetime

import httpx

from signal_miner.feeds.common import (
    FeedSchemaError,
    country_from_location,
    fetch_json,
    html_to_text,
    save_raw,
)
from signal_miner.models import Listing

URL = "https://boards-api.greenhouse.io/v1/boards/{board}/jobs"


def parse(payload: dict, company: str) -> list[Listing]:
    if not isinstance(payload, dict) or not isinstance(payload.get("jobs"), list):
        raise FeedSchemaError("Greenhouse: expected {'jobs': [...]}")
    out = []
    for j in payload["jobs"]:
        try:
            location = (j.get("location") or {}).get("name", "")
            posted = j.get("first_published") or j.get("updated_at")
            out.append(
                Listing(
                    source="greenhouse",
                    company=company,
                    external_id=str(j["id"]),
                    title=j["title"].strip(),
                    location=location,
                    country=country_from_location(location),
                    url=j["absolute_url"],
                    posted=datetime.fromisoformat(posted).date() if posted else None,
                    description=html_to_text(j.get("content", "")),
                )
            )
        except KeyError as e:
            raise FeedSchemaError(f"Greenhouse job missing field {e}") from e
    return out


def pull(client: httpx.Client, board: str = "databricks", company: str = "Databricks",
         archive: bool = True) -> list[Listing]:
    payload = fetch_json(client, URL.format(board=board), params={"content": "true"})
    if archive:
        save_raw(f"greenhouse_{board}", payload)
    return parse(payload, company)
