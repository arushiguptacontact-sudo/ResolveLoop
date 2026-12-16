# ADR 0002 · Postgres with pgvector for data and retrieval

**Status:** accepted (Week 1) · **Deciders:** FDE, Jonas Becker (fictional)

## Context
The agent needs relational account and transaction data for Text2SQL, a policy corpus for retrieval, a checkpointer for paused cases, and an approvals table. Data & Platform wants one store with least-privilege roles.

## Decision
**Postgres 16 + pgvector** for tables, embeddings, checkpoints and approvals. The agent uses a **read-only role** (`resolveloop_ro`) on allow-listed tables. Locally it runs via docker-compose (`pgvector/pgvector:pg16`).

## Alternatives
- **Separate vector database:** a second store to secure and pay for, with no benefit at ~30 policies.
- **SQLite:** no roles, so no real least-privilege test.

## Consequences
It maps directly onto each platform: **Lakebase** (Databricks' Postgres-based OLTP) and **Aurora PostgreSQL** (AWS). The hosted choice for Cloud Run (Cloud SQL vs Neon) is a Week 2 ADR.
