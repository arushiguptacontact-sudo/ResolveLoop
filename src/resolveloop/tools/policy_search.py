"""Semantic search over the Ferrow policy pack (pgvector, cosine distance)."""

from __future__ import annotations

import os

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row
from pydantic import BaseModel

from resolveloop.config import REPO_ROOT  # noqa: F401  (loads .env)
from resolveloop.retrieval.embed import embed_query

MAX_K = 8


class PolicyHit(BaseModel):
    chunk_id: str
    policy_id: str
    section: int
    title: str
    text: str
    score: float  # cosine similarity, higher is closer

    @property
    def citation(self) -> str:
        return f"{self.policy_id} §{self.section}"


def search(query: str, k: int = 5, dsn: str | None = None,
           max_per_policy: int = 2) -> list[PolicyHit]:
    """Top-k sections, at most `max_per_policy` from any one policy, so a single close
    document cannot crowd out the others (found in Week 4: an APP-scam complaint got five
    sections of the unauthorised-payments policy and none of the APP-scam policy)."""
    k = max(1, min(k, MAX_K))
    vec = embed_query(query)
    with psycopg.connect(dsn or os.environ["DATABASE_URL_RO"], row_factory=dict_row) as conn:
        register_vector(conn)
        rows = conn.execute(
            "SELECT chunk_id, policy_id, section, title, text, "
            "1 - (embedding <=> %s::vector) AS score "
            "FROM policy_chunks ORDER BY embedding <=> %s::vector LIMIT %s",
            (vec, vec, k * 6),
        ).fetchall()
    out: list[PolicyHit] = []
    per: dict[str, int] = {}
    for r in rows:
        if per.get(r["policy_id"], 0) >= max_per_policy:
            continue
        per[r["policy_id"]] = per.get(r["policy_id"], 0) + 1
        out.append(PolicyHit(**r))
        if len(out) == k:
            break
    return out
