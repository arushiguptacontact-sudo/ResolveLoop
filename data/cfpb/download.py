"""Download CFPB complaint narratives from the CFPB's FOIA narratives archive.

    uv run python data/cfpb/download.py            # Jan–Aug 2026 exports (~150 MB)
    uv run python data/cfpb/download.py --all      # every export, Dec 2011 – Aug 2026

The CFPB stopped publishing narratives in the live database on 14 Aug 2026
(API release 24). The live bulk export (complaints.csv.zip) is now metadata
only. Narratives received 1 Dec 2011 – 14 Aug 2026 remain available as
period exports in the FOIA electronic reading room:
https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/

Files land in data/cfpb/raw/ (git-ignored: large, and they hold real people's
scrubbed stories).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import httpx

BASE = "https://files.consumerfinance.gov/f/documents/CCDB_Export_{}.zip"
RECENT = [
    "15_January_2026_through_February_2026",
    "16_March_2026",
    "17_April_2026",
    "18_May_2026",
    "19_June_2026",
    "20_July_2026",
    "21_August_2026",
]
OLDER = [
    "1_December_2011_through_April_2018",
    "2_May_2018_through_April_2021",
    "3_May_2021_through_October_2022",
    "4_November_2022_through_August_2023",
    "5_September_2023_through_March_2024",
    "6_April_2024_through_July_2024",
    "7_August_2024_through_October_2024",
    "8_November_2024_through_December_2024",
    "9_January_2025_through_February_2025",
    "10_March_2025_through_April_2025",
    "11_May_2025_through_June_2025",
    "12_July_2025_through_August_2025",
    "13_September_2025_through_October_2025",
    "14_November_2025_through_December_2025",
]
RAW_DIR = Path(__file__).resolve().parent / "raw"


def download_one(name: str, raw_dir: Path = RAW_DIR) -> Path:
    raw_dir.mkdir(parents=True, exist_ok=True)
    out = raw_dir / f"CCDB_Export_{name}.zip"
    if out.exists():
        print(f"have  {out.name}")
        return out
    tmp = out.with_suffix(".part")
    with httpx.stream("GET", BASE.format(name), timeout=120, follow_redirects=True,
                      headers={"Accept-Encoding": "identity"}) as r:
        r.raise_for_status()
        with tmp.open("wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
    tmp.rename(out)
    print(f"saved {out.name} ({out.stat().st_size / 1e6:.0f} MB)")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true", help="download every export (several GB)")
    args = ap.parse_args()
    for name in (OLDER + RECENT) if args.all else RECENT:
        download_one(name)


if __name__ == "__main__":
    main()
