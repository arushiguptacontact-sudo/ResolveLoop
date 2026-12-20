"""Create the database, roles and schema.

    uv run python -m resolveloop.db.bootstrap

Connects as a superuser via BOOTSTRAP_DATABASE_URL (default: the local socket as
the current OS user, which is how Homebrew Postgres is set up) to create the
`resolveloop` owner role, the `resolveloop_ro` read-only role and the database.
Then applies schema.sql as the owner. Idempotent.
"""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from psycopg import sql

from resolveloop.config import REPO_ROOT  # noqa: F401  (loads .env)

SCHEMA = Path(__file__).with_name("schema.sql")


def _parts(url: str) -> tuple[str, str, str]:
    u = urlparse(url)
    return u.username or "", u.password or "", (u.path or "/").lstrip("/")


def bootstrap() -> None:
    owner_url = os.environ["DATABASE_URL"]
    ro_url = os.environ["DATABASE_URL_RO"]
    owner, owner_pw, dbname = _parts(owner_url)
    ro, ro_pw, _ = _parts(ro_url)
    admin_url = os.getenv("BOOTSTRAP_DATABASE_URL", "postgresql:///postgres")

    with psycopg.connect(admin_url, autocommit=True) as admin:
        for role, pw in ((owner, owner_pw), (ro, ro_pw)):
            exists = admin.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone()
            stmt = "ALTER ROLE {} WITH LOGIN PASSWORD {}" if exists else \
                "CREATE ROLE {} WITH LOGIN PASSWORD {}"
            admin.execute(sql.SQL(stmt).format(sql.Identifier(role), sql.Literal(pw)))
        # Hosted admins (Neon, Lakebase) are not superusers: since PG16, CREATE DATABASE ...
        # OWNER needs the admin to be able to SET ROLE to the owner. Harmless for a superuser.
        is_super = admin.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user"
                                 ).fetchone()[0]
        if not is_super:
            admin.execute(sql.SQL("GRANT {} TO CURRENT_USER").format(sql.Identifier(owner)))
        if not admin.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,)).fetchone():
            admin.execute(sql.SQL("CREATE DATABASE {} OWNER {}").format(
                sql.Identifier(dbname), sql.Identifier(owner)))
        for setting in ("statement_timeout = '5s'", "default_transaction_read_only = on"):
            admin.execute(sql.SQL("ALTER ROLE {} SET " + setting).format(sql.Identifier(ro)))
        print(f"roles {owner}, {ro} and database {dbname} ready")

    # The vector extension needs superuser to create; do it in the target DB as admin.
    with psycopg.connect(admin_url, dbname=dbname, autocommit=True) as admin:
        admin.execute("CREATE EXTENSION IF NOT EXISTS vector")

    with psycopg.connect(owner_url, autocommit=True) as conn:
        conn.execute(SCHEMA.read_text())
    print("schema applied")


if __name__ == "__main__":
    bootstrap()
