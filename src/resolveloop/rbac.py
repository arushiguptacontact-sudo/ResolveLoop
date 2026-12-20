"""Role-based access control (ADR 0012): per-user API keys, three roles, four-eyes approval.

    uv run python -m resolveloop.rbac add --name "Priya Raman" --role approver --out .env.users
    uv run python -m resolveloop.rbac list
    uv run python -m resolveloop.rbac revoke --user priya-raman
    uv run python -m resolveloop.rbac seed-demo --out .env.users   # the fictional demo cast

Every request carries `X-API-Key`. The key is hashed (SHA-256: keys are random 32-byte tokens,
so a slow KDF adds nothing) and looked up in `app_users`. Identity, and so the approver on
record, comes from the key, never from the request body. `RESOLVELOOP_API_KEY` stays as an
operator break-glass key: it can read and file, but it cannot approve money.

New keys are written once to a gitignored `.env.*` file, never printed.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import secrets
from dataclasses import dataclass
from pathlib import Path

import psycopg
from fastapi import Header, HTTPException

from resolveloop.config import REPO_ROOT

ROLES = ("handler", "approver", "auditor")
# The single source of truth for who may do what. "operator" is the break-glass key only.
PERMISSIONS: dict[str, frozenset[str]] = {
    "handler": frozenset({"case:read", "case:file"}),
    "approver": frozenset({"case:read", "case:file", "approval:decide"}),
    "auditor": frozenset({"case:read"}),
    "operator": frozenset({"case:read", "case:file"}),
}
DEMO_USERS = (("Tom Okafor", "handler"), ("Priya Raman", "approver"),
              ("Jonas Becker", "approver"), ("Ines Varga", "auditor"))


@dataclass(frozen=True)
class Principal:
    user_id: str
    name: str
    role: str

    @property
    def permissions(self) -> frozenset[str]:
        return PERMISSIONS.get(self.role, frozenset())

    def can(self, perm: str) -> bool:
        return perm in self.permissions


OPERATOR = Principal("operator", "Operator (break-glass)", "operator")


def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def authenticate(key: str | None) -> Principal | None:
    if not key:
        return None
    breakglass = os.getenv("RESOLVELOOP_API_KEY")
    if breakglass and secrets.compare_digest(key, breakglass):
        return OPERATOR
    # Lookup by hash: the hash of a random 256-bit key leaks nothing useful through timing.
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        row = c.execute("SELECT user_id, display_name, role FROM app_users "
                        "WHERE key_hash = %s AND active", (key_hash(key),)).fetchone()
    return Principal(*row) if row else None


def require(perm: str):
    """FastAPI dependency: 401 without a valid key, 403 without the permission."""
    def dep(x_api_key: str | None = Header(default=None)) -> Principal:
        p = authenticate(x_api_key)
        if p is None:
            raise HTTPException(401, "invalid API key")
        if not p.can(perm):
            raise HTTPException(403, f"your role ({p.role}) cannot do this ({perm})")
        return p
    dep.__name__ = f"require_{perm.replace(':', '_')}"
    return dep


# ---- user management (CLI) -----------------------------------------------------------------

def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def add_user(name: str, role: str) -> tuple[str, str]:
    if role not in ROLES:
        raise ValueError(f"role must be one of {ROLES}")
    user_id, key = _slug(name), secrets.token_urlsafe(32)
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        c.execute("INSERT INTO app_users (user_id, display_name, role, key_hash) "
                  "VALUES (%s, %s, %s, %s) ON CONFLICT (user_id) DO UPDATE SET "
                  "display_name = EXCLUDED.display_name, role = EXCLUDED.role, "
                  "key_hash = EXCLUDED.key_hash, active = true",
                  (user_id, name, role, key_hash(key)))
    return user_id, key  # re-adding a user rotates their key


def revoke(user_id: str) -> bool:
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        return c.execute("UPDATE app_users SET active = false WHERE user_id = %s",
                         (user_id,)).rowcount == 1


def _write_keys(out: Path, pairs: list[tuple[str, str, str]]) -> None:
    """Append `KEY_<USER>=...` lines (with the role as a comment) to a gitignored env file."""
    if not out.name.startswith(".env."):
        raise SystemExit("--out must be a .env.* file so it stays gitignored")
    lines = [ln for ln in (out.read_text().splitlines() if out.exists() else [])
             if not any(ln.startswith(f"KEY_{u.upper().replace('-', '_')}=") for u, _, _ in pairs)]
    for user_id, role, key in pairs:
        lines.append(f"KEY_{user_id.upper().replace('-', '_')}={key}  # {role}")
    out.write_text("\n".join(lines) + "\n")
    out.chmod(0o600)


def main() -> None:
    ap = argparse.ArgumentParser(prog="resolveloop.rbac")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--name", required=True)
    a.add_argument("--role", required=True, choices=ROLES)
    a.add_argument("--out", default=".env.users")
    sub.add_parser("list")
    r = sub.add_parser("revoke")
    r.add_argument("--user", required=True)
    d = sub.add_parser("seed-demo")
    d.add_argument("--out", default=".env.users")
    args = ap.parse_args()

    if args.cmd in ("add", "seed-demo"):
        users = [(args.name, args.role)] if args.cmd == "add" else list(DEMO_USERS)
        pairs = []
        for name, role in users:
            uid, key = add_user(name, role)
            pairs.append((uid, role, key))
        out = REPO_ROOT / args.out
        _write_keys(out, pairs)
        print(f"{len(pairs)} user(s) ready: {', '.join(f'{u} ({r})' for u, r, _ in pairs)}; "
              f"keys in {out.name} (gitignored)")
    elif args.cmd == "list":
        with psycopg.connect(os.environ["DATABASE_URL"]) as c:
            for row in c.execute("SELECT user_id, display_name, role, active FROM app_users "
                                 "ORDER BY role, user_id"):
                print(*row, sep="\t")
    else:
        print("revoked" if revoke(args.user) else "no such user")


if __name__ == "__main__":
    main()
