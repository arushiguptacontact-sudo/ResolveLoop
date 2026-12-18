"""Seed synthetic customers, accounts and transactions for every local complaint set.

    uv run python -m resolveloop.db.seed

Reads the local (git-ignored) complaint files: golden + holdout + discovery
sample. Replaces all synthetic rows, so it is safe to rerun.
"""

from __future__ import annotations

import json
import os
from collections.abc import Iterable

import psycopg
from psycopg.types.json import Jsonb

from resolveloop.config import REPO_ROOT
from resolveloop.datasets.cfpb import Complaint
from resolveloop.datasets.synth import SynthCase, build

SOURCES = [
    REPO_ROOT / "evals" / "datasets" / "golden.jsonl",
    REPO_ROOT / "evals" / "datasets" / "holdout.jsonl",
    REPO_ROOT / "data" / "cfpb" / "processed" / "discovery_sample.jsonl",
]


def load_complaints() -> list[Complaint]:
    seen, out = set(), []
    for path in SOURCES:
        if not path.exists():
            if path == SOURCES[0]:
                raise FileNotFoundError(f"{path} missing: run `python data/cfpb/sample.py "
                                        "build` (or `materialise` from the manifest)")
            continue  # holdout / discovery are optional (absent in CI)
        for line in path.open():
            c = Complaint.model_validate_json(line)
            if c.complaint_id not in seen:
                seen.add(c.complaint_id)
                out.append(c)
    return out


def write(conn: psycopg.Connection, cases: Iterable[SynthCase]) -> int:
    n = 0
    with conn.cursor() as cur:
        cur.execute("TRUNCATE cases, promotions, transactions, accounts, customers CASCADE")
        for s in cases:
            c = s.customer
            cur.execute("INSERT INTO customers VALUES (%s,%s,%s,%s,%s)",
                        (c["customer_id"], c["name_token"], c["country"], c["vulnerable_flag"],
                         c["created_at"]))
            cur.executemany(
                "INSERT INTO accounts VALUES (%(account_id)s,%(customer_id)s,%(product)s,"
                "%(status)s,%(opened_at)s,%(closed_at)s,%(balance_eur)s)", s.accounts)
            cur.executemany(
                "INSERT INTO transactions VALUES (%(txn_id)s,%(account_id)s,%(customer_id)s,"
                "%(ts)s,%(amount_eur)s,%(direction)s,%(type)s,%(merchant)s,%(status)s,"
                "%(fee_flag)s,%(reference)s)", s.transactions)
            for p in s.promotions:
                cur.execute("INSERT INTO promotions VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                            (p["promo_id"], p["customer_id"], p["account_id"], p["name"],
                             Jsonb(p["conditions"]), p["conditions_met_at"], p["paid_at"],
                             p["amount_eur"]))
            k = s.case
            cur.execute("INSERT INTO cases (case_id, complaint_id, customer_id, received_date, "
                        "expected, narrative) VALUES (%s,%s,%s,%s,%s,%s)",
                        (k["case_id"], k["complaint_id"], k["customer_id"], k["received_date"],
                         Jsonb(k["expected"]), k.get("narrative")))
            n += 1
    conn.commit()
    return n


def main() -> None:
    complaints = load_complaints()
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        n = write(conn, (build(c) for c in complaints))
        counts = {t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                  for t in ("customers", "accounts", "transactions", "promotions", "cases")}
    print(json.dumps({"seeded_cases": n, **counts}))


if __name__ == "__main__":
    main()
