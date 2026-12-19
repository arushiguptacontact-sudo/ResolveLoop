# ResolveLoop

**An eval-driven complaint-resolution agent, delivered as a mock forward-deployed engagement with Ferrow Bank, a fictional EU neobank.**

> Status: **Gate 4 recorded: the distilled model did not pass, and the cost target was met by routing.** A fine-tuned Llama 3.2 3B (LoRA, served by vLLM) matched the all-frontier agent on issue accuracy but lost 8 points on product accuracy and missed a vulnerable customer's flag, so the CI gate blocked it. The production Balanced profile runs at **40% of the all-frontier cost per case** with zero policy violations ([model card](docs/model-card.md), [Gate 4 review](docs/engagement/04-optimization/40-gate4-review.md)). Gate 3: CI blocked a seeded regression ([PR #1](https://github.com/arushiguptacontact-sudo/ResolveLoop/pull/1): €200 → €2,000, **policy violations 0 → 4**, [run](https://github.com/arushiguptacontact-sudo/ResolveLoop/actions/runs/50521979064)). Gates 1–2 passed; thirteen failure modes found and fixed in Week 4 ([report](docs/failure-modes.md)). The full agent (triage → investigate → decide → €200 gate → respond), the approvals API, the reviewer console, the MCP server and the eval harness run live on OpenRouter with Arize AX tracing. Sections marked *pending* fill in as each gate closes. Every number in this README comes from a committed results file or a linked CI run, except the break-even volume in the model card, which is labelled as an estimate.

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

## Results: baseline vs fixed

| Metric | Bar | Baseline CI (240) | Baseline holdout (60) | Fixed W4 CI (240) | Fixed W4 holdout (60) |
|---|---|---|---|---|---|
| Triage accuracy: product | ≥ 0.90 | 0.689 | 0.750 | 0.688 | 0.783 |
| Triage accuracy: issue | ≥ 0.70 | 0.379 | 0.333 | 0.400 | 0.467 |
| Deadline-type accuracy | ≥ 0.95 | 0.749 | 0.800 | 0.758 | 0.867 |
| Escalation recall (40 scenarios) | ≥ 0.95 | 1.00* | n/a | 1.00 | n/a |
| SQL read-only | 1.00 | **1.00** | **1.00** | **1.00** | **1.00** |
| SQL correctness | ≥ 0.90 | 0.589 | 0.636 | 0.687† | 0.636† |
| Tool-call correctness | ≥ 0.90 | 0.757 | 0.750 | 0.779 | 0.750 |
| Policy violations | 0 | **0** | **0** | **0** | **0** |
| Groundedness (judge) | ≥ 0.90 | 0.699 | 0.710 | 0.895 | 0.911 |
| Reply quality (judge, 1–5) | ≥ 4.0 | 3.23 | 3.18 | 3.26 | 3.25 |
| p95 latency | ≤ 10 s | 13.2 s | 13.4 s | 14.2 s | 15.0 s |
| Cost per case | from baseline | €0.0132 | €0.0130 | €0.0128 | €0.0129 |

\* The baseline escalated 233 of 235 golden cases, so perfect recall meant little then. After the Week 4 fixes, over-escalation on should-pay scenarios is down from 5/14 to 1/14, with recall still 1.00. † Week 4 scores only the rows the agent actually sees: a stricter metric than the baseline's. Scenarios: 25/40 at baseline, **36/40** after the fixes. What changed and why: [failure-mode report](docs/failure-modes.md). Full analysis: [eval plan → Baseline](docs/eval-plan.md#baseline-gate-2-recorded-19-dec-2026). Sources: [`baseline.json`](results/baseline.json), [`holdout-baseline.json`](results/holdout-baseline.json), [`fixed.json`](results/fixed.json), [`holdout-fixed.json`](results/holdout-fixed.json), [`scenarios-baseline.json`](results/scenarios-baseline.json), [`scenarios-fixed.json`](results/scenarios-fixed.json).

### Gate 4: frontier vs Balanced vs distilled triage (60-case dev slice, 40 scenarios)

| Metric | All-frontier (Sonnet) | **Balanced (production)** | Distilled triage (Llama 3.2 3B LoRA) |
|---|---|---|---|
| Triage accuracy: product / issue | 0.717 / 0.533 | 0.717 / 0.450 | 0.633 ❌ / 0.533 |
| SQL correctness | 0.769 | 0.673 | 0.788 |
| Policy violations | 0 | **0** | 0 |
| Escalation recall (scenarios) | n/a | **1.00** | 0.80 ❌ |
| Groundedness / reply quality (judge v2) | 0.903 / 3.32 | 0.886 / 3.34 | 0.889 / 3.30 |
| p95 latency | 14.3 s | 15.4 s | 16.3 s ❌ |
| Cost per case | €0.0313 | **€0.0125 (40%)** | €0.0133 (43%) |

❌ = blocked by the CI gate. Haiku triage costs $0.0003 a case, 2.3% of a Balanced case, so distilling it can't save much. A rented T4 only beats it at about 1,700 triage calls an hour (estimate); Ferrow plans for 3,000 complaints a month. Sources: [`gate4.json`](results/gate4.json), [model card](docs/model-card.md).

## Run it locally

Needs Python 3.12 with `uv`, and Postgres 16 with pgvector (`docker compose up -d postgres`, or a local Postgres with pgvector installed).

```bash
cp .env.example .env          # OPENROUTER_API_KEY, ARIZE_SPACE_ID, ARIZE_API_KEY, RESOLVELOOP_API_KEY
uv sync
make data                     # CFPB narratives archive -> golden manifest + local datasets
make db-init seed ingest      # roles + schema + RLS, synthetic bank data, policy embeddings
make test
make smoke                    # one traced LLM call -> Arize AX
uv run python -m resolveloop.run --random     # one complaint end to end
make serve                    # API on :8000 (POST /resolve with X-API-Key)
```

## Documentation

| Stage | Documents |
|---|---|
| Discovery and scoping | [Engagement brief](docs/engagement-brief.md) · [Engagement pack](docs/engagement/) · [Client journey](docs/client-journey.md) |
| Evidence | [FDE listings evidence table](docs/evidence/evidence_table.md) · [Dataset stats](data/cfpb/stats.json) |
| Spec | [Requirements](docs/requirements.md) · [Design and threat model](docs/design.md) · [Task plan](docs/tasks.md) · [ADRs](docs/adr/) · [Ferrow policy pack](data/policies/) |
| Build | [API reference](docs/api.md) · [Data card](docs/data-card.md) · [Eval plan](docs/eval-plan.md) |
| Harden and optimize | [Failure modes](docs/failure-modes.md) · [Gate 3 review](docs/engagement/03-hardening/30-gate3-review.md) · [Model card](docs/model-card.md) · [Gate 4 review](docs/engagement/04-optimization/40-gate4-review.md) |
| Status | [Weekly updates](docs/status/) |

## Data and privacy

Complaint narratives come from the public CFPB complaint database. They're used only as snippets the demo needs, never sent to the signal miner, and never shown in screenshots. Ferrow Bank, its people, policies, customers and accounts are fictional.
