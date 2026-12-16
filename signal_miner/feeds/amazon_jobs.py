"""AWS listings via amazon.jobs search JSON.

The endpoint is undocumented and can change, so every page is archived with
the date and validated against a strict pydantic model: a schema change
raises FeedSchemaError instead of silently producing a wrong count.
"""

from __future__ import annotations

from datetime import datetime

import httpx
from pydantic import BaseModel, ValidationError

from signal_miner.feeds.common import (
    ISO3_TO_ISO2,
    FeedSchemaError,
    fetch_json,
    html_to_text,
    save_raw,
)
from signal_miner.models import Listing

URL = "https://www.amazon.jobs/en/search.json"
PAGE_SIZE = 100


class _Job(BaseModel):
    id_icims: str
    title: str
    normalized_location: str | None = None
    country_code: str | None = None
    job_path: str
    posted_date: str | None = None
    description: str = ""
    basic_qualifications: str = ""
    preferred_qualifications: str = ""
    company_name: str | None = None


class _Page(BaseModel):
    hits: int
    jobs: list[_Job]


def _validate(payload: dict) -> _Page:
    try:
        return _Page.model_validate(payload)
    except ValidationError as e:
        raise FeedSchemaError(f"amazon.jobs response changed shape: {e}") from e


def parse(page: _Page, company: str = "AWS") -> list[Listing]:
    out = []
    for j in page.jobs:
        posted = None
        if j.posted_date:
            try:
                posted = datetime.strptime(j.posted_date, "%B %d, %Y").date()
            except ValueError:
                posted = None
        desc = "\n\n".join(
            html_to_text(s)
            for s in (j.description, j.basic_qualifications, j.preferred_qualifications)
            if s
        )
        out.append(
            Listing(
                source="amazon_jobs",
                company=company,
                external_id=j.id_icims,
                title=j.title.strip(),
                location=j.normalized_location or "",
                country=ISO3_TO_ISO2.get((j.country_code or "").upper(), "??"),
                url=f"https://www.amazon.jobs{j.job_path}",
                posted=posted,
                description=desc,
            )
        )
    return out


def pull(client: httpx.Client, query: str = "forward deployed engineer", max_pages: int = 5,
         archive: bool = True) -> list[Listing]:
    listings: list[Listing] = []
    pages = []
    for i in range(max_pages):
        payload = fetch_json(
            client,
            URL,
            params={"base_query": query, "result_limit": PAGE_SIZE, "offset": i * PAGE_SIZE,
                    "sort": "recent"},
        )
        pages.append(payload)
        page = _validate(payload)
        listings.extend(parse(page))
        if (i + 1) * PAGE_SIZE >= page.hits or not page.jobs:
            break
    if archive:
        save_raw("amazon_jobs", pages)
    return listings
