# ResolveLoop

**An eval-driven complaint-resolution agent, delivered as a mock forward-deployed engagement with Ferrow Bank, a fictional EU neobank.**

> Status: **Gate 1 passed** (spec and eval bar agreed). Next: Week 2 · first working slice. Sections marked *pending* fill in as each gate closes. Every number in this README comes from a committed results file; none are estimates.

Ferrow Bank's complaints team keeps missing response deadlines. Complaints arrive as free text, and handlers spend most of each case on triage, transaction lookups and finding the right policy before they can reply. ResolveLoop triages each complaint, investigates it against account data and policy, proposes a remedy, pauses for a human on refunds over €200, and drafts a cited reply. Every change, including a distilled small model, has to pass one eval gate before it ships.

## The engagement brief

Discovery and scoping are complete, and **Gate 1 passed**. Read the one-page [engagement brief](docs/engagement-brief.md), the full [engagement pack](docs/engagement/), or the agreed [eval bar](docs/engagement/02-scoping/13-success-criteria.md).

## Why this project: evidence from the listings

The signal miner pulls live FDE listings and engineering posts each week. Latest table: [docs/evidence/evidence_table.md](docs/evidence/evidence_table.md).

## Client journey

How the engagement looks from Ferrow Bank's side. Detail per stage: [docs/client-journey.md](docs/client-journey.md).

```mermaid
flowchart LR
  S1[1 Discovery<br/>brief + current flow] --> S2[2 Scoping<br/>SOW + eval bar] --> G1{Gate 1<br/>client sign-off}
  G1 --> S3[3 First slice<br/>live URL + trace] --> S4[4 Baseline<br/>scorecard] --> G2{Gate 2<br/>baseline recorded}
  G2 --> S5[5 Hardening<br/>failure modes + CI] --> G3{Gate 3<br/>CI blocks regression}
  G3 --> S6[6 Optimization<br/>cost table] --> G4{Gate 4<br/>small model passes}
  G4 --> S7[7 Handover<br/>runbook + closeout] --> G5{Gate 5<br/>public demo}
  classDef key fill:#dbe8f7,stroke:#2f6fb5,stroke-width:2px;
  class G3 key
```

## Architecture

*Pending (Gate 2).* There are three layers (serve, observe and evaluate, improve) and one eval gate that every change must pass.

## Results: baseline vs fixed vs distilled

*Pending (Gates 2–4).*

## Run it locally

```bash
cp .env.example .env          # add OPENROUTER_API_KEY, ARIZE_SPACE_ID, ARIZE_API_KEY
uv sync
uv run pytest
uv run python -m resolveloop.smoke          # one traced LLM call → Arize AX
uv run python -m signal_miner.cli all       # refresh the evidence table
```

## Documentation

| Stage | Documents |
|---|---|
| Discovery and scoping | [Engagement brief](docs/engagement-brief.md) · [Engagement pack](docs/engagement/) · [Client journey](docs/client-journey.md) |
| Evidence | [FDE listings evidence table](docs/evidence/evidence_table.md) · [Dataset stats](data/cfpb/stats.json) |
| Spec | [Requirements](docs/requirements.md) · [Design and threat model](docs/design.md) · [Task plan](docs/tasks.md) · [ADRs](docs/adr/) · [Ferrow policy pack](data/policies/) |
| Status | [Weekly updates](docs/status/) |

## Data and privacy

Complaint narratives come from the public CFPB complaint database. They're used only as snippets the demo needs, never sent to the signal miner, and never shown in screenshots. Ferrow Bank, its people, policies, customers and accounts are fictional.
