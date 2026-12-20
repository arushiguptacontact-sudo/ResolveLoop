"""Provision a hosted Postgres (Neon for the live demo, Lakebase for the Databricks port).

    uv run python -m resolveloop.db.provision --admin-url "$NEON_DATABASE_URL" --out .env.neon

Given an admin connection string, it:
1. creates the owner and read-only roles with fresh random passwords, the `resolveloop`
   database, pgvector and the schema with row-level security (same code as local, `bootstrap`);
2. seeds **only the 40 synthetic scenarios** (`evals/scenarios/*.yaml`, written for this
   project), so no CFPB complaint text leaves the machine;
3. embeds the policy pack.

The two connection strings for the new database are written to `--out` (a gitignored
`.env.*` file), never printed. Run any command against the hosted database with
`set -a; . ./.env.neon; set +a` before it. Re-running is safe: roles get new passwords and
the out file is rewritten.
"""

from __future__ import annotations

import argparse
import os
import secrets
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlparse

import psycopg

from resolveloop.config import REPO_ROOT

OWNER, RO, DBNAME = "resolveloop", "resolveloop_ro", "resolveloop"


def direct(url: str) -> str:
    """Neon's pooled host (`ep-...-pooler.`) runs PgBouncer in transaction mode, which can't
    run CREATE DATABASE reliably; its direct host is the same name without `-pooler`."""
    return url.replace("-pooler.", ".", 1)


def app_urls(admin_url: str, owner_pw: str, ro_pw: str, dbname: str = DBNAME) -> tuple[str, str]:
    """Owner and read-only URLs on the admin URL's (direct) host, keeping its TLS settings."""
    u = urlparse(direct(admin_url))
    host = u.hostname + (f":{u.port}" if u.port else "")
    q = dict(parse_qsl(u.query))
    q.setdefault("sslmode", "require")
    q.pop("channel_binding", None)  # not every client library supports it; TLS still required
    query = urlencode(q)
    mk = lambda user, pw: f"postgresql://{user}:{quote(pw, safe='')}@{host}/{dbname}?{query}"  # noqa: E731
    return mk(OWNER, owner_pw), mk(RO, ro_pw)


def provision(admin_url: str, out: Path) -> None:
    from resolveloop.db import bootstrap, ingest_policies
    from resolveloop.evals import scenarios

    owner_url, ro_url = app_urls(admin_url, secrets.token_urlsafe(24), secrets.token_urlsafe(24))
    admin_url = direct(admin_url)
    os.environ |= {"BOOTSTRAP_DATABASE_URL": admin_url, "DATABASE_URL": owner_url,
                   "DATABASE_URL_RO": ro_url}
    bootstrap.bootstrap()
    sc = scenarios.load_scenarios()
    with psycopg.connect(owner_url) as conn:
        scenarios.seed(conn, sc)
    print(f"seeded {len(sc)} synthetic scenarios (no CFPB text)")
    ingest_policies.main()
    out.write_text(f"DATABASE_URL={owner_url}\nDATABASE_URL_RO={ro_url}\n")
    out.chmod(0o600)
    print(f"wrote {out.name} (connection strings; gitignored)")


def main() -> None:
    ap = argparse.ArgumentParser(prog="resolveloop.db.provision")
    ap.add_argument("--admin-url", required=True, help="admin connection string (from .env)")
    ap.add_argument("--out", required=True, help="gitignored env file, e.g. .env.neon")
    args = ap.parse_args()
    out = (REPO_ROOT / args.out) if not os.path.isabs(args.out) else Path(args.out)
    if not out.name.startswith(".env."):
        raise SystemExit("--out must be a .env.* file so it stays gitignored")
    provision(args.admin_url, out)


if __name__ == "__main__":
    main()
