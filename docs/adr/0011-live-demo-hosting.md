# ADR 0011 · Live demo hosting: Cloud Run + Neon, synthetic scenarios only

**Status:** accepted (Week 6) · **Deciders:** FDE, project owner, Jonas Becker (fictional, platform)

## Context
SOW DL4 needs one live URL. The design left the hosted Postgres open ("Cloud SQL or Neon"). It needs pgvector, row-level security and a role that can create roles. Constraints: a small budget, a new GCP project with no GPU quota (I23), and the rule that CFPB complaint text is not copied to third-party hosts.

## Decision
- **API:** Cloud Run, europe-west4, CPU only, min 0 / max 2 instances, built by Cloud Build with a dedicated build identity. Secrets live in Secret Manager, readable only by the runtime service account `resolveloop-api` (`deploy/cloudrun.sh`).
- **Database:** Neon free plan in Frankfurt (pgvector supported, scales to zero). The smallest Cloud SQL instance costs roughly $10 a month for a demo that is idle most of the time.
- **Data:** the hosted database holds **only the 40 synthetic scenarios** and the policy pack, seeded by `resolveloop.db.provision`. The same code provisions Lakebase for the Databricks port.
- **Access:** public URL; every endpoint except `/health` needs the API key. The OpenRouter key has a hard spend limit.

## Consequences
- The first request after 5 idle minutes is about 1 s slower while Neon wakes.
- Cloud Run's `run.app` domain intercepts `/healthz`, so the API also serves `/health`.
- Not for real customer data: production would use Ferrow-controlled Postgres, private networking and service identities (closeout risks).
