"""CFPB narratives -> Ferrow Bank complaint datasets.

Pipeline: read archive exports -> keep rows with a narrative -> map the US
taxonomy to Ferrow's EU taxonomy (data/cfpb/product_map.yaml) -> scrub extra
personal data -> localise currency ($ -> €) -> stratified samples.

Privacy rule: the repo commits only manifests (complaint IDs + labels).
Narratives are rebuilt locally from the public archive by `materialise`.
"""

from __future__ import annotations

import csv
import io
import random
import re
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path

import yaml
from pydantic import BaseModel

from resolveloop.config import REPO_ROOT

CFPB_DIR = REPO_ROOT / "data" / "cfpb"
RAW_DIR = CFPB_DIR / "raw"
TAXONOMY_PATH = CFPB_DIR / "product_map.yaml"
NARRATIVE_COL = "Consumer complaint narrative"
MIN_CHARS, MAX_CHARS = 200, 4000

csv.field_size_limit(10**9)


class Complaint(BaseModel):
    complaint_id: str
    date_received: str
    product_eu: str
    issue_eu: str
    cfpb_product: str
    cfpb_sub_product: str
    cfpb_issue: str
    cfpb_sub_issue: str
    company_response: str
    timely: str
    narrative: str = ""


class ManifestRow(BaseModel):
    complaint_id: str
    split: str  # ci | holdout
    product_eu: str
    issue_eu: str
    cfpb_product: str
    cfpb_issue: str
    company_response: str


# ---------------------------------------------------------------- taxonomy


class Taxonomy:
    def __init__(self, path: Path = TAXONOMY_PATH):
        spec = yaml.safe_load(path.read_text())
        self.eu_products: dict[str, str] = spec["eu_products"]
        self.eu_issues: dict[str, str] = spec["eu_issues"]
        self.product_rules: list[dict] = spec["products"]
        self.issue_rules: list[dict] = spec["issues"]
        for r in self.product_rules:
            assert r["eu"] in self.eu_products, f"unknown EU product {r['eu']}"
        for r in self.issue_rules:
            assert r["eu"] in self.eu_issues, f"unknown EU issue {r['eu']}"

    def product(self, cfpb_product: str, sub_product: str) -> str | None:
        for r in self.product_rules:
            if r["cfpb_product"] != cfpb_product:
                continue
            if "sub_products" in r and sub_product not in r["sub_products"]:
                continue
            return r["eu"]
        return None

    def issue(self, issue: str, sub_issue: str) -> str | None:
        for r in self.issue_rules:
            if "issues" in r and issue not in r["issues"]:
                continue
            if "sub_issues" in r and sub_issue not in r["sub_issues"]:
                continue
            return r["eu"]
        return None

    def map_row(self, row: dict) -> tuple[str, str] | None:
        p = self.product(row["Product"], row.get("Sub-product", ""))
        i = self.issue(row["Issue"], row.get("Sub-issue", ""))
        return (p, i) if p and i else None


# ---------------------------------------------------------------- text


_SCRUB = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[EMAIL]"),
    (re.compile(r"https?://\S+|www\.\S+"), "[URL]"),
    (re.compile(r"\b(?:\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b"), "[PHONE]"),
    (re.compile(r"\b\d{9,19}\b"), "[NUMBER]"),  # account / card / reference numbers
]
_AMOUNT = re.compile(r"\{\$([\d,]+(?:\.\d{2})?)\}|\$\s?([\d,]+(?:\.\d{2})?)")


def scrub(text: str) -> str:
    """Extra redaction on top of CFPB's own XXXX scrubbing."""
    for pat, repl in _SCRUB:
        text = pat.sub(repl, text)
    return text


def localise(text: str) -> str:
    """CFPB writes amounts as {$123.00}; Ferrow is a euro bank."""
    return _AMOUNT.sub(lambda m: f"€{m.group(1) or m.group(2)}", text)


# Every complaint is addressed to Ferrow Bank, so the US bank / fintech / lender it was
# filed against becomes "Ferrow Bank". This also keeps real firms' names out of a demo
# about a fictional bank's conduct. Longest names first so "Wells Fargo Bank" wins.
_BRANDS = sorted([
    "JPMorgan Chase", "Chase Bank", "Chase", "Capital One", "Bank of America", "Wells Fargo",
    "Well Fargo", "Citibank", "Citi", "Goldman Sachs", "Apple Card", "Synchrony Bank",
    "Synchrony", "Comenity Capital Bank", "Comenity", "Target RED Card", "SoFi", "Chime",
    "PayPal", "Venmo", "Cash App", "Cashapp", "CashApp", "Block, Inc.", "BMO", "Western Union",
    "Affirm, Inc.", "Affirm", "Klarna", "Upstart", "GreenSky", "GoodLeap", "OppLoans", "OppFi",
    "Kovo Credit", "Kovo", "American Express", "Amex", "Barclays", "Ally Bank", "Ally",
    "Morgan Stanley Private Bank", "Morgan Stanley", "PNC", "Openbank", "Santander Bank, N.A.",
    "Santander", "Truist", "Discover", "Navy Federal Credit Union", "Navy Federal", "U.S. Bank",
    "US Bank", "TD Bank", "Varo", "MoneyLion", "Robinhood", "Credit One Bank", "Credit One",
    "Citizens Bank", "Fifth Third", "KeyBank", "USAA",
    "FirstBank Puerto Rico", "Early Warning Services", "Coinbase", "Revolut", "Acima",
    "Sofi", "SOFI", "AMX", "TD bank", "Citi Bank", "JP Morgan Chase", "JP Morgan", "JPMorgan",
    "OneMain Financial", "OneMain", "One Main", "Commenity",
    # common spelling variants (matching is case-sensitive so "chase them up" survives)
    "CHASE", "PAYPAL", "Paypal", "paypal", "cashapp", "Cash app", "CAPITAL ONE",
    "Capital one", "WELLS FARGO", "Wells fargo", "CHIME", "Bank Of America",
    "BANK OF AMERICA", "CITIBANK", "Synchrony bank", "AMERICAN EXPRESS", "AMEX",
], key=len, reverse=True)
_BRAND_RE = re.compile(r"\b(?:" + "|".join(re.escape(b) for b in _BRANDS) + r")(?:'s|s)?\b")
_TERMS = [(re.compile(r"\bZelle\b", re.I), "instant transfer"),
          (re.compile(r"\bACH\b"), "bank transfer")]


# Payment apps and money-transfer services become "Ferrow Pay" (Ferrow's wallet), not
# "Ferrow Bank": the app name is often the only clue that a complaint is about the payments
# product (found in the first live eval: product accuracy fell when the cue was erased).
# Applied before _BRAND_RE, so the duplicates in _BRANDS never match.
_WALLETS = sorted(["PayPal", "PAYPAL", "Paypal", "paypal", "Venmo", "Cash App", "Cash app",
                   "Cashapp", "CashApp", "cashapp", "Western Union", "Coinbase", "Revolut",
                   "MoneyGram", "Moneygram", "Remitly", "Wise"],
                  key=len, reverse=True)
_WALLET_RE = re.compile(r"\b(?:" + "|".join(re.escape(w) for w in _WALLETS) + r")(?:'s)?\b")

# Words in a respondent's legal name that say nothing about which firm it is.
_COMPANY_STOP = {"bank", "banks", "national", "association", "n.a.", "na", "inc", "inc.", "llc",
                 "corp", "corporation", "company", "co", "co.", "the", "of", "financial",
                 "services", "holdings", "group", "usa", "us", "fsb", "card", "credit", "and",
                 "international", "payments", "&", "trust", "federal", "first"}


# First words of respondent names that are ordinary words: use them with the next word.
_COMPANY_GENERIC = {"american", "capital", "discover", "ally", "target", "citizens", "fifth",
                    "navy", "early", "regions", "united", "community", "home", "pacific",
                    "western", "eastern", "one", "state", "city", "peoples", "union", "bread",
                    "frontier", "premier", "prime", "mission", "pioneer", "summit", "green"}


def company_pattern(company: str) -> re.Pattern[str] | None:
    """Per-row safety net from the CFPB respondent name: its first distinctive word (plus the
    next word when the first is an ordinary word, e.g. "American Express"), in any
    capitalisation as long as it starts with a capital (so "chase them" survives), with an
    optional plural/possessive and a trailing "Bank"."""
    words = [w.strip(".,") for w in re.split(r"[\s,]+", company or "") if w.strip(".,")]
    idx = next((i for i, w in enumerate(words)
                if w.lower() not in _COMPANY_STOP and len(w) >= 2), None)
    if idx is None:
        return None
    key = words[idx]
    if key.lower() in _COMPANY_GENERIC:
        if idx + 1 >= len(words):
            return None
        nxt = words[idx + 1]
        body = (re.escape(key[0].upper()) + "(?i:" + re.escape(key[1:]) + r")\s+"
                + re.escape(nxt[0].upper()) + "(?i:" + re.escape(nxt[1:]) + ")")
    else:
        body = re.escape(key[0].upper()) + "(?i:" + re.escape(key[1:]) + ")"
    return re.compile(rf"\b{body}(?:'s|s)?(?:\s+(?i:bank))?\b")


# Consumer brands of a respondent that its legal name doesn't contain. Applied only to that
# respondent's complaints, because some are also ordinary first names.
_COMPANY_ALIASES = {"goldman": ["Marcus"], "jpmorgan": ["Chase"], "block": ["Cash App"],
                    "sutton": ["Upgrade"]}


def _to_ferrow(name: str):
    return lambda m: name + ("'s" if m.group(0).endswith("'s") else "")


def rebrand(text: str, company: str = "") -> str:
    text = _WALLET_RE.sub(_to_ferrow("Ferrow Pay"), text)
    text = _BRAND_RE.sub(_to_ferrow("Ferrow Bank"), text)
    pat = company_pattern(company)
    if pat:
        text = pat.sub(_to_ferrow("Ferrow Bank"), text)
    low = (company or "").lower()
    for key, aliases in _COMPANY_ALIASES.items():
        if key in low:
            for a in aliases:
                text = re.sub(rf"\b{re.escape(a)}(?:'s)?\b", _to_ferrow("Ferrow Bank"), text)
    text = re.sub(r"Ferrow Bank(?:\s+by)?\s+Ferrow Bank", "Ferrow Bank", text)
    text = re.sub(r"Ferrow Bank/Ferrow Bank", "Ferrow Bank", text)
    text = re.sub(r"Ferrow Bank(?:\s+Bank)+", "Ferrow Bank", text)
    for pat2, repl in _TERMS:
        text = pat2.sub(repl, text)
    return text


def clean_narrative(text: str, company: str = "") -> str:
    return rebrand(localise(scrub(text.strip())), company)


# ---------------------------------------------------------------- reading


def iter_rows(raw_dir: Path = RAW_DIR) -> Iterator[dict]:
    zips = sorted(raw_dir.glob("CCDB_Export_*.zip"))
    if not zips:
        raise FileNotFoundError(f"No CCDB exports in {raw_dir}. Run data/cfpb/download.py.")
    for zp in zips:
        with zipfile.ZipFile(zp) as z:
            for name in z.namelist():
                with z.open(name) as fh:
                    yield from csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8", newline=""))


def iter_complaints(tax: Taxonomy, rows: Iterable[dict] | None = None) -> Iterator[Complaint]:
    seen: set[str] = set()
    for row in rows if rows is not None else iter_rows():
        text = (row.get(NARRATIVE_COL) or "").strip()
        if not (MIN_CHARS <= len(text) <= MAX_CHARS):
            continue
        mapped = tax.map_row(row)
        if not mapped:
            continue
        key = text[:200]
        if key in seen:  # drop duplicate submissions
            continue
        seen.add(key)
        yield Complaint(
            complaint_id=row["Complaint ID"],
            date_received=row["Date received"],
            product_eu=mapped[0],
            issue_eu=mapped[1],
            cfpb_product=row["Product"],
            cfpb_sub_product=row.get("Sub-product", ""),
            cfpb_issue=row["Issue"],
            cfpb_sub_issue=row.get("Sub-issue", ""),
            company_response=row.get("Company response to consumer", ""),
            timely=row.get("Timely response?", ""),
            narrative=clean_narrative(text, row.get("Company", "")),
        )


# ---------------------------------------------------------------- sampling


def stratified_sample(pool: list[Complaint], per_product: int, seed: int,
                      min_per_issue: int = 2) -> list[Complaint]:
    """Equal cases per product; within a product, issues proportional with a floor."""
    rng = random.Random(seed)
    by_product: dict[str, dict[str, list[Complaint]]] = defaultdict(lambda: defaultdict(list))
    for c in sorted(pool, key=lambda c: c.complaint_id):
        by_product[c.product_eu][c.issue_eu].append(c)

    out: list[Complaint] = []
    for product in sorted(by_product):
        issues = by_product[product]
        total = sum(len(v) for v in issues.values())
        quota = {i: max(min_per_issue, round(per_product * len(v) / total))
                 for i, v in issues.items()}
        quota = {i: min(q, len(issues[i])) for i, q in quota.items()}
        # Trim or top up the largest issues until the product hits per_product exactly.
        order = sorted(quota, key=lambda i: -len(issues[i]))
        while sum(quota.values()) > per_product:
            i = next(i for i in order if quota[i] > min_per_issue)
            quota[i] -= 1
        while sum(quota.values()) < per_product:
            i = next((i for i in order if quota[i] < len(issues[i])), None)
            if i is None:
                break
            quota[i] += 1
        for issue, q in quota.items():
            out.extend(rng.sample(issues[issue], q))
    return out


def split_holdout(golden: list[Complaint], frac: float, seed: int) -> dict[str, str]:
    """Return complaint_id -> 'ci' | 'holdout', stratified by product."""
    rng = random.Random(seed)
    by_product: dict[str, list[Complaint]] = defaultdict(list)
    for c in golden:
        by_product[c.product_eu].append(c)
    split = {}
    for product in sorted(by_product):
        items = sorted(by_product[product], key=lambda c: c.complaint_id)
        hold = set(c.complaint_id for c in rng.sample(items, round(len(items) * frac)))
        for c in items:
            split[c.complaint_id] = "holdout" if c.complaint_id in hold else "ci"
    return split


def label_counts(items: Iterable[Complaint]) -> dict[str, dict[str, int]]:
    out: dict[str, Counter] = defaultdict(Counter)
    for c in items:
        out[c.product_eu][c.issue_eu] += 1
    return {p: dict(v.most_common()) for p, v in sorted(out.items())}
