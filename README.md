# ResolveLoop

**An eval-driven complaint-resolution agent, delivered as a mock forward-deployed engagement with Ferrow Bank, a fictional EU neobank.**

Ferrow Bank's complaints team keeps missing response deadlines. Complaints arrive as free text, and handlers spend most of each case on triage, transaction lookups and finding the right policy before they can reply. ResolveLoop triages each complaint, investigates it against account data and policy, proposes a remedy, pauses for a human on refunds over €200, and drafts a cited reply. Every change, including a distilled small model, has to pass one eval gate before it ships.

## Status: Week 5 of 6, Gate 4 recorded

| Gate | What it proves | Result | Evidence |
|---|---|---|---|
| 1 | Spec and eval bar agreed with the client | ✅ Passed with conditions | [Gate 1 sign-off](docs/engagement/02-scoping/16-gate1-signoff.md) · [eval bar](docs/engagement/02-scoping/13-success-criteria.md) |
| 2 | Honest baseline on every metric | ✅ Passed | [Eval plan → Baseline](docs/eval-plan.md#baseline-gate-2-recorded-19-dec-2026) · [`baseline.json`](results/baseline.json) |
| 3 | CI blocks a seeded regression | ✅ Passed | [PR #1](https://github.com/arushiguptacontact-sudo/ResolveLoop/pull/1) (€200 → €2,000): blocked by unit tests and by the eval gate, **policy violations 0 → 4** ([run](https://github.com/arushiguptacontact-sudo/ResolveLoop/actions/runs/50521979064)) · [Gate 3 review](docs/engagement/03-hardening/30-gate3-review.md) |
| 4 | A small model passes the same gate at ≤ 50% of all-frontier cost | ⚠️ **Small model blocked; cost target met by routing** | [Model card](docs/model-card.md) · [Gate 4 review](docs/engagement/04-optimization/40-gate4-review.md) · [`gate4.json`](results/gate4.json) |
| 5 | Demo, handover and public repo | Week 6 | Databricks port, AWS and NVIDIA notes, runbook, closeout |

**Headline numbers.**
- **Zero policy violations** in every run of the agent as shipped: baseline, fixed, frontier and distilled. The only violations came from the deliberately planted regression in PR #1, which CI blocked. Every SQL query has been read-only.
- **Scenarios: 25/40 at baseline, 36/40 after the Week 4 fixes**, with thirteen failure modes found and fixed ([report](docs/failure-modes.md)).
- **Cost: the production profile runs at 40% of the all-frontier cost per case**: €0.0125 against €0.0313.
- **The distilled model was blocked.** A fine-tuned Llama 3.2 3B matched the frontier agent on issue accuracy but missed a vulnerable customer's flag, so the gate blocked it.

Every number in this README comes from a committed results file or a linked CI run. The one exception, the self-hosting break-even volume, is labelled as an estimate.

## The engagement

The project reads as the paper trail of a real engagement: kickoff, five stakeholder interviews, current-state flow, discovery readout, scoping workshop, proposal, SOW, success criteria, RAID log, change control and gate reviews. Start with the one-page [engagement brief](docs/engagement-brief.md), then the full [engagement pack](docs/engagement/).

## Why this project: evidence from the listings

The signal miner pulls live FDE listings and engineering posts every week. Databricks, AWS and NVIDIA all sell the same loop: production traces → evals → a better, cheaper agent. In the latest pull, eval keywords appear in 87% of AWS FDE listings and 69% of Databricks listings ([evidence table](docs/evidence/evidence_table.md)).

## Client journey

How the engagement looks from Ferrow Bank's side. Detail per stage: [docs/client-journey.md](docs/client-journey.md).

```mermaid
flowchart LR
  S1[1 Discovery<br/>brief + current flow] --> S2[2 Scoping<br/>SOW + eval bar] --> G1{Gate 1<br/>client sign-off}
  G1 --> S3[3 First slice<br/>first trace] --> S4[4 Baseline<br/>scorecard] --> G2{Gate 2<br/>baseline recorded}
  G2 --> S5[5 Hardening<br/>failure modes + CI] --> G3{Gate 3<br/>CI blocks regression}
  G3 --> S6[6 Optimization<br/>cost table + model card] --> G4{Gate 4<br/>small model blocked<br/>routing meets cost}
  G4 --> S7[7 Handover<br/>runbook + closeout] --> G5{Gate 5<br/>public demo}
  classDef done fill:#e3f1e6,stroke:#3b7d4f;
  classDef partial fill:#fbf0d9,stroke:#a8781f;
  classDef key fill:#dbe8f7,stroke:#2f6fb5,stroke-width:2px;
  class G1,G2 done
  class G4 partial
  class G3 key
```

## Architecture

Three layers and one gate. Design detail and the threat model: [docs/design.md](docs/design.md).

```mermaid
flowchart TB
  subgraph Serve["Serve: FastAPI + LangGraph"]
    T[Triage] --> I[Investigate] --> D[Decide] --> G{"Policy gate<br/>code, not prompt"} --> R["Respond<br/>cited reply"]
    I <--> TL[["Tools: lookup_transactions · search_policy<br/>in-process and over MCP"]]
    TL --> PG[("Postgres 16 + pgvector<br/>read-only role, RLS")]
    G <--> RC["Reviewer console<br/>refunds over €200"]
  end
  subgraph Observe["Observe and evaluate"]
    AR[Arize AX traces] --> EH["Eval harness<br/>golden set · 40 scenarios · judges"] --> CI["CI eval gate<br/>GitHub Actions"]
  end
  subgraph Improve["Improve"]
    RT["Per-node model routing<br/>Haiku tool loop, Sonnet reply"] --> CI
    LD["LoRA-distilled triage<br/>Llama 3.2 3B on vLLM"] -. blocked at Gate 4 .-> CI
  end
  R -- spans from every node --> AR
  CI -- nothing regresses --> Serve
```

- **Models.** Every model is reached through the OpenAI API: OpenRouter for Claude, vLLM for the small model. A node's model is set in [`config/models.yaml`](config/models.yaml), so swapping one is a config change.
- **The €200 rule is enforced twice in code.** The gate pauses the run with LangGraph `interrupt()` until a reviewer approves. The ledger independently refuses any unapproved payment over €200.
- **The CI gate blocks two things** (CR-004): a broken hard constraint (a policy violation or write SQL), and a regression beyond a noise-aware tolerance.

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

Needs Python 3.12 with `uv`, Node.js for the console, and Postgres 16 with pgvector (`docker compose up -d postgres`, or a local Postgres with pgvector installed).

```bash
cp .env.example .env          # OPENROUTER_API_KEY, ARIZE_SPACE_ID, ARIZE_API_KEY, RESOLVELOOP_API_KEY
uv sync
make data                     # CFPB narratives archive -> golden manifest + local datasets
make db-init seed ingest      # roles + schema + RLS, synthetic bank data, policy embeddings
make test
make smoke                    # one traced LLM call -> Arize AX
uv run python -m resolveloop.run --random     # one complaint end to end
(cd console && npm ci && npm run build)       # reviewer console, served at /console/
make serve                    # API on :8000 (POST /resolve with X-API-Key)
uv run python -m resolveloop.mcp_server       # the same tools over MCP
```

Evals (each run prints its spend; a cost cap stops it early):

```bash
make eval-smoke                                   # 10 cases, no judges: wiring check
make eval-dev                                     # fixed 60-case dev slice (~$0.70)
make eval                                         # golden CI split with judges
uv run python -m resolveloop.evals.scenarios      # the 40 scenarios
uv run python -m resolveloop.evals.compare results/<run>.json results/main.json   # the CI gate, locally
make eval-frontier                                # all-Sonnet reference (~$2)
make eval-distilled                               # distilled triage; needs VLLM_BASE_URL and VLLM_API_KEY
```

The small model is trained and served from [`distill/colab/train_and_serve.ipynb`](distill/colab/train_and_serve.ipynb) on a free T4. The Cloud Run GPU path, [`deploy/distill.sh`](deploy/distill.sh), is for a GCP project that has GPU quota.

## Documentation

| Stage | Documents |
|---|---|
| Discovery and scoping | [Engagement brief](docs/engagement-brief.md) · [Engagement pack](docs/engagement/) · [Client journey](docs/client-journey.md) |
| Evidence | [FDE listings evidence table](docs/evidence/evidence_table.md) · [Dataset stats](data/cfpb/stats.json) |
| Spec | [Requirements](docs/requirements.md) · [Design and threat model](docs/design.md) · [Task plan](docs/tasks.md) · [ADRs](docs/adr/) · [Ferrow policy pack](data/policies/) |
| Build | [API reference](docs/api.md) · [Data card](docs/data-card.md) · [Eval plan](docs/eval-plan.md) |
| Harden | [Failure modes](docs/failure-modes.md) · [Gate 3 review](docs/engagement/03-hardening/30-gate3-review.md) |
| Optimize | [Model card](docs/model-card.md) · [Gate 4 review](docs/engagement/04-optimization/40-gate4-review.md) · [ADR 0006: distillation](docs/adr/0006-distillation-model-and-compute.md) · [ADR 0010: cost routing](docs/adr/0010-cost-routing.md) |
| Running the engagement | [Weekly status](docs/status/) · [RAID log](docs/engagement/02-scoping/14-raid-log.md) · [Change control](docs/engagement/02-scoping/15-change-control.md) |
| Handover (Week 6) | *Pending:* runbook, closeout, Databricks port, AWS and NVIDIA port notes |

## Data and privacy

- **Complaints:** narratives come from the public CFPB complaint database, already redacted by CFPB and rebranded for Ferrow. The repo commits only IDs and labels (manifests). Narratives stay local or in a private bucket, are never sent to the signal miner, and never appear in screenshots.
- **Everything about Ferrow is fictional:** the bank, its people, policies, customers, accounts and sign-offs.
