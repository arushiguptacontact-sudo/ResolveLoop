"""HTTP fetch, raw-pull archiving and text helpers shared by the feeds."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

import httpx

from signal_miner.models import today_str

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
RAW_DIR = DATA_DIR / "raw"

# Generic client name on purpose: no personal details in outbound requests.
USER_AGENT = "resolveloop-signal-miner/0.1 (+research; low-rate)"
FDE_TITLE = re.compile(r"forward[\s-]*deploy|\bFDE\b", re.IGNORECASE)


class FeedSchemaError(RuntimeError):
    """Raised when a feed's response no longer has the shape we parse. Fail loudly."""


def is_fde_title(title: str) -> bool:
    return bool(FDE_TITLE.search(title))


def http_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(
        # gzip/deflate only: httpx's zstd decoder fails on some large chunked responses.
        headers={"User-Agent": USER_AGENT, "Accept": "application/json",
                 "Accept-Encoding": "gzip, deflate"},
        timeout=30,
        follow_redirects=True,
        transport=transport,
    )


def fetch_json(client: httpx.Client, url: str, params: dict[str, Any] | None = None) -> Any:
    resp = client.get(url, params=params)
    resp.raise_for_status()
    return resp.json()


def save_raw(source: str, payload: Any, day: str | None = None) -> Path:
    """Archive the raw response under data/raw/<date>/<source>.json so pulls are reproducible."""
    out = RAW_DIR / (day or today_str()) / f"{source}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False))
    return out


_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"[ \t\r\f\v]+")


def html_to_text(raw: str) -> str:
    """Greenhouse double-escapes HTML; unescape twice, strip tags, tidy whitespace."""
    text = html.unescape(html.unescape(raw or ""))
    text = re.sub(r"<(br|/p|/li|/h\d)\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = _TAG.sub(" ", text)
    text = _WS.sub(" ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


# Minimal country-name → ISO2 map for location strings that only carry a name.
COUNTRY_NAMES = {
    "united kingdom": "GB", "uk": "GB", "england": "GB", "london": "GB",
    "germany": "DE", "munich": "DE", "berlin": "DE",
    "netherlands": "NL", "amsterdam": "NL",
    "ireland": "IE", "dublin": "IE",
    "france": "FR", "spain": "ES", "italy": "IT", "sweden": "SE", "switzerland": "CH",
    "poland": "PL", "denmark": "DK", "belgium": "BE",
    "united states": "US", "usa": "US", "canada": "CA", "brazil": "BR", "mexico": "MX",
    "japan": "JP", "south korea": "KR", "korea": "KR", "singapore": "SG", "india": "IN",
    "australia": "AU", "china": "CN", "taiwan": "TW", "united arab emirates": "AE",
}
US_STATES = re.compile(
    r"\b(california|new york|washington|virginia|maryland|texas|massachusetts|illinois|"
    r"colorado|georgia|d\.c\.|remote - us)\b",
    re.IGNORECASE,
)
ISO3_TO_ISO2 = {
    "USA": "US", "GBR": "GB", "DEU": "DE", "NLD": "NL", "IRL": "IE", "FRA": "FR", "ESP": "ES",
    "ITA": "IT", "SWE": "SE", "CHE": "CH", "POL": "PL", "BRA": "BR", "CAN": "CA", "JPN": "JP",
    "KOR": "KR", "SGP": "SG", "IND": "IN", "AUS": "AU", "ARE": "AE", "ISR": "IL", "MEX": "MX",
}


def country_from_location(location: str) -> str:
    loc = location.lower()
    # Prefer the last comma-separated part ("London, United Kingdom").
    for part in reversed([p.strip() for p in re.split(r"[,;/]", loc) if p.strip()]):
        if part in COUNTRY_NAMES:
            return COUNTRY_NAMES[part]
    for name, code in COUNTRY_NAMES.items():
        if re.search(rf"\b{re.escape(name)}\b", loc):
            return code
    if US_STATES.search(loc) or loc.strip() == "remote":
        return "US"
    return "??"
