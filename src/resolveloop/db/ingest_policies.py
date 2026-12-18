"""Chunk the policy pack by section, embed locally, and load into policy_chunks.

    uv run python -m resolveloop.db.ingest_policies

One chunk per `## §n` section, so every retrieved passage has a citable
`policy_id §n`. Idempotent: replaces all chunks.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

import psycopg
import yaml
from pgvector.psycopg import register_vector

from resolveloop.config import REPO_ROOT
from resolveloop.retrieval.embed import embed_passages

PACK = REPO_ROOT / "data" / "policies"
SECTION = re.compile(r"^## §(\d+)\s+(.+?)\s*$", re.M)


@dataclass
class Chunk:
    chunk_id: str
    policy_id: str
    section: int
    title: str
    text: str


def chunk_file(path: Path) -> list[Chunk]:
    _, front, body = path.read_text().split("---", 2)
    meta = yaml.safe_load(front)
    pid, ptitle = meta["policy_id"], meta["title"]
    matches = list(SECTION.finditer(body))
    out = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        content = body[m.end():end].strip()
        n, heading = int(m.group(1)), m.group(2)
        out.append(Chunk(chunk_id=f"{pid}§{n}", policy_id=pid, section=n,
                         title=f"{ptitle}: {heading}",
                         text=f"{pid} §{n} {ptitle}: {heading}. {content}"))
    return out


def all_chunks(pack: Path = PACK) -> list[Chunk]:
    return [c for p in sorted(pack.rglob("*.md")) if p.name != "README.md"
            for c in chunk_file(p)]


def main() -> None:
    chunks = all_chunks()
    vectors = embed_passages([c.text for c in chunks])
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute("TRUNCATE policy_chunks")
            cur.executemany(
                "INSERT INTO policy_chunks VALUES (%s,%s,%s,%s,%s,%s)",
                [(c.chunk_id, c.policy_id, c.section, c.title, c.text, v)
                 for c, v in zip(chunks, vectors, strict=True)])
        conn.commit()
    print(f"loaded {len(chunks)} policy chunks from {len({c.policy_id for c in chunks})} policies")


if __name__ == "__main__":
    main()
