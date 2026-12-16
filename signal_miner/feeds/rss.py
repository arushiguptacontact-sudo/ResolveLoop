"""Recent engineering-blog posts from the three target companies.

Used as context for the account research brief (what each vendor is shipping
now), not for counts.
"""

from __future__ import annotations

from datetime import date
from time import mktime

import feedparser
import httpx
from pydantic import BaseModel

from signal_miner.feeds.common import save_raw

FEEDS = {
    "Databricks": "https://www.databricks.com/feed",
    "AWS": "https://aws.amazon.com/blogs/machine-learning/feed/",
    "NVIDIA": "https://developer.nvidia.com/blog/feed/",
}

# Posts mentioning any of these are kept as "loop" signals.
LOOP_KEYWORDS = (
    "eval", "agent", "trace", "tracing", "guardrail", "flywheel", "distill", "fine-tun",
    "lora", "mlflow", "agentcore", "nemo", "observability", "optimi",
)


class Post(BaseModel):
    company: str
    title: str
    url: str
    published: date | None = None
    loop_signal: bool = False


def parse(company: str, xml: str) -> list[Post]:
    feed = feedparser.parse(xml)
    posts = []
    for e in feed.entries:
        published = None
        stamp = e.get("published_parsed") or e.get("updated_parsed")
        if stamp:
            published = date.fromtimestamp(mktime(stamp))
        text = f"{e.get('title', '')} {e.get('summary', '')}".lower()
        posts.append(
            Post(
                company=company,
                title=e.get("title", "").strip(),
                url=e.get("link", ""),
                published=published,
                loop_signal=any(k in text for k in LOOP_KEYWORDS),
            )
        )
    return posts


def pull(client: httpx.Client, archive: bool = True) -> list[Post]:
    posts: list[Post] = []
    for company, url in FEEDS.items():
        resp = client.get(url, headers={"Accept": "application/rss+xml, application/xml"})
        resp.raise_for_status()
        parsed = parse(company, resp.text)
        posts.extend(parsed)
        if archive:
            save_raw(f"rss_{company.lower()}", [p.model_dump(mode="json") for p in parsed])
    return posts
