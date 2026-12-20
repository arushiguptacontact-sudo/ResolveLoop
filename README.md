# ResolveLoop

**An eval-driven complaint-resolution agent, delivered as a mock forward-deployed engagement with Ferrow Bank, a fictional EU neobank. Every change ships only through one eval gate, and every decision is recorded below with its reason.**

**Live demo:** https://resolveloop-api-ligdtx2rra-ez.a.run.app (Cloud Run, europe-west4; personal API key on request; synthetic data only)

## In 60 seconds

**The problem.** Ferrow Bank's complaints team misses response deadlines. Complaints arrive as free text, and handlers spend about two-thirds of each case finding things (the right product, the customer's transactions, the governing policy) before they can write a reply.

**What ResolveLoop does.** It triages the complaint, looks up the customer's transactions with read-only SQL, retrieves the policy sections that apply, proposes a remedy, **pauses for a second person on any refund over €200**, and drafts a reply with citations. A handler checks and sends it. A reviewer console holds the approval queue, the case log and a form for filing new complaints, with role-based access and four-eyes approval.

**What it proves, with numbers** (all from committed results files):
- **Zero policy violations** in every run of the shipped agent. The only violations came from a deliberately planted regression, which CI blocked (policy violations 0 → 4, [PR #1](https://github.com/arushiguptacontact-sudo/ResolveLoop/pull/1)).
- **25 → 36 of 40 scenarios** after finding and fixing thirteen failure modes ([report](docs/failure-modes.md)).
- **40% of the all-frontier cost per case** (€0.0125 against €0.0313), from routing each step to the cheapest model that holds the bar.
- **Ported to Databricks with matching scores:** 37/40 on MLflow 3 and 39/40 on Lakebase, against 36/40 before the port, with zero violations.

**What didn't work.** A distilled 3B triage model matched the frontier model on issue labels, but missed a vulnerable customer, and it cost *more* than the per-token model it replaced. The gate blocked it, and it isn't deployed ([model card](docs/model-card.md)). Classification accuracy is below the agreed bar, so the closeout recommends **handler-assist, not autonomy** ([closeout](docs/closeout.md)).

## Status: Week 6, live and handed over; Gate 5 pending the demo video

| Gate | What it proves | Result | Evidence |
|---|---|---|---|
| 1 | Spec and eval bar agreed with the client | ✅ Passed with conditions | [Gate 1 sign-off](docs/engagement/02-scoping/16-gate1-signoff.md) · [eval bar](docs/engagement/02-scoping/13-success-criteria.md) |
| 2 | Honest baseline on every metric | ✅ Passed | [Eval plan → Baseline](docs/eval-plan.md#baseline-gate-2-recorded-19-dec-2026) · [`baseline.json`](results/baseline.json) |
| 3 | CI blocks a seeded regression | ✅ Passed | [PR #1](https://github.com/arushiguptacontact-sudo/ResolveLoop/pull/1) (€200 → €2,000): blocked by unit tests and by the eval gate, **policy violations 0 → 4** ([run](https://github.com/arushiguptacontact-sudo/ResolveLoop/actions/runs/50521979064)) · [Gate 3 review](docs/engagement/03-hardening/30-gate3-review.md) |
| 4 | A small model passes the same gate at ≤ 50% of all-frontier cost | ⚠️ **Small model blocked; cost target met by routing** | [Model card](docs/model-card.md) · [Gate 4 review](docs/engagement/04-optimization/40-gate4-review.md) · [`gate4.json`](results/gate4.json) |
| 5 | Demo, handover and public repo | 🟡 Live URL, RBAC, Databricks port, runbook and closeout done; video and going public pending | [Closeout](docs/closeout.md) · [runbook](docs/runbook.md) · [Databricks port](docs/ports/databricks.md) |

## Client journey

How the engagement looks from Ferrow Bank's side. Detail per stage: [docs/client-journey.md](docs/client-journey.md).

```mermaid
flowchart LR
  S1[1 Discovery<br/>brief + current flow] --> S2[2 Scoping<br/>SOW + eval bar] --> G1{Gate 1<br/>client sign-off}
  G1 --> S3[3 First slice<br/>first trace] --> S4[4 Baseline<br/>scorecard] --> G2{Gate 2<br/>baseline recorded}
  G2 --> S5[5 Hardening<br/>failure modes + CI] --> G3{Gate 3<br/>CI blocks regression}
  G3 --> S6[6 Optimization<br/>cost table + model card] --> G4{Gate 4<br/>small model blocked<br/>routing meets cost}
  G4 --> S7[7 Handover<br/>live URL + runbook + closeout] --> G5{Gate 5<br/>public demo}
  classDef done fill:#e3f1e6,stroke:#3b7d4f;
  classDef partial fill:#fbf0d9,stroke:#a8781f;
  classDef key fill:#dbe8f7,stroke:#2f6fb5,stroke-width:2px;
  class G1,G2 done
  class G4,G5 partial
  class G3 key
```

## Architecture

Three layers and one gate. Design detail and the threat model: [docs/design.md](docs/design.md).

```mermaid
flowchart TB
  subgraph Serve["Serve: FastAPI + LangGraph on Cloud Run"]
    T[Triage] --> I[Investigate] --> D[Decide] --> G{"Policy gate<br/>code, not prompt"} --> R["Respond<br/>cited reply"]
    I <--> TL[["Tools: lookup_transactions · search_policy<br/>in-process and over MCP"]]
    TL --> PG[("Postgres 16 + pgvector<br/>read-only role, RLS")]
    G <--> RC["Reviewer console<br/>roles + four-eyes approval"]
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

\* The baseline escalated 233 of 235 golden cases, so perfect recall meant little then. After the Week 4 fixes, over-escalation on should-pay scenarios is down from 5/14 to 1/14, with recall still 1.00. † Week 4 scores only the rows the agent actually sees, a stricter metric than the baseline's. Scenarios: 25/40 at baseline, **36/40** after the fixes. Sources: [`baseline.json`](results/baseline.json), [`holdout-baseline.json`](results/holdout-baseline.json), [`fixed.json`](results/fixed.json), [`holdout-fixed.json`](results/holdout-fixed.json), [`scenarios-baseline.json`](results/scenarios-baseline.json), [`scenarios-fixed.json`](results/scenarios-fixed.json).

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

❌ = blocked by the CI gate. Haiku triage costs $0.0003 a case, 2.3% of a Balanced case, so distilling it can't save much. A rented T4 only beats it at about 1,700 triage calls an hour (an estimate, the one number in this README that isn't measured); Ferrow plans for 3,000 complaints a month. Sources: [`gate4.json`](results/gate4.json), [model card](docs/model-card.md).

## Decision log

Every decision in the project, with the reason and where the evidence lives. The detailed records are the [ADRs](docs/adr/), the [change log](docs/engagement/02-scoping/15-change-control.md) (CR-*), the [RAID log](docs/engagement/02-scoping/14-raid-log.md) (I* = issue), the [failure-mode report](docs/failure-modes.md) (F*) and the gate reviews.

### The ten decisions that shaped the project

| # | Decision | Why | Evidence |
|---|---|---|---|
| 1 | Run it as a **gated client engagement** (discovery, scoping, five gates), not as a code demo | FDE work is engagements. Each gate forces evidence: a signed scope, an honest baseline, a red CI run, a cost table, a handover | [Engagement pack](docs/engagement/) · [client journey](docs/client-journey.md) |
| 2 | **Agree the eval bar before building**, then publish a baseline that missed 8 of 12 bars | A target set after seeing results is reporting, not evaluation. The honest baseline is what made the later improvements credible | [Success criteria](docs/engagement/02-scoping/13-success-criteria.md) · [Gate 2](docs/eval-plan.md#baseline-gate-2-recorded-19-dec-2026) |
| 3 | **The €200 approval rule lives in code**, enforced twice (the gate pauses; the ledger refuses) and **measured from `bar.yaml`, not from the code under test** | Complaint text can carry prompt injection, so money can't depend on a prompt. While preparing Gate 3 I found the gate, the ledger and the metric shared one constant: raising it would have switched off all three, and CI would have stayed green | [F13](docs/failure-modes.md) · [Gate 3 review](docs/engagement/03-hardening/30-gate3-review.md): violations 0 → 4 |
| 4 | **CI blocks on hard constraints and noise-aware regressions, not on the bar** | The baseline was below the bar on 8 metrics, so blocking on the bar would fail every PR and teach the team to ignore red. Identical runs differ by up to 7.5 points, so the tolerance is measured, not guessed | [CR-004](docs/engagement/02-scoping/15-change-control.md) · I16 |
| 5 | **Route each step to the cheapest model that holds the bar:** Haiku for the tool loop, Sonnet only for the customer-facing reply | The reply carries the groundedness and quality bars; triage, SQL and decide don't need a frontier model. Result: 40% of the all-frontier cost per case, with no safety regression | [ADR 0010](docs/adr/0010-cost-routing.md) · [CR-003](docs/engagement/02-scoping/15-change-control.md) · [`gate4.json`](results/gate4.json) |
| 6 | **Try distilling triage, and don't ship it when the gate says no** | It missed a vulnerable customer (escalation recall 1.00 → 0.80) and lost 8 points on product accuracy. Haiku triage is only 2.3% of a case's cost, and self-hosting breaks even at about 1,700 calls an hour against Ferrow's 3,000 a month | [Model card](docs/model-card.md) · [Gate 4 review](docs/engagement/04-optimization/40-gate4-review.md) |
| 7 | **Text-to-SQL behind three independent layers:** sqlglot allow-lists, a read-only role, and row-level security scoped to one customer | The model writes the SQL, so the database has to make a bad query harmless, not just unlikely. The function allow-list is what stops the model calling `set_config()` to switch customers | [ADR 0008](docs/adr/0008-customer-scoping-with-rls.md) · SQL read-only 100% in every run |
| 8 | **A platform-neutral core, one deep port (Databricks), one-page notes for AWS and NVIDIA** | All three vendors sell the same traces → evals → cheaper-agent loop. One deep port proves portability; three would be sprawl. Matching scores on Databricks show the core really is neutral | [Databricks port](docs/ports/databricks.md) · [AWS](docs/ports/aws.md) · [NVIDIA](docs/ports/nvidia.md) |
| 9 | **Recommend handler-assist, not autonomy** | Every safety and cost bar is met, and every classification bar is missed (partly because the source labels are unreliable). The honest recommendation is a pilot where handlers check every draft | [Closeout](docs/closeout.md) |
| 10 | **RBAC with four-eyes approval, enforced in the API and again in the ledger** | With one shared key and a free-text approver field, anyone could record "Priya Raman" approving their own €1,000 refund. Ferrow's policy (FP-RM-01 §2) requires a second person, so the approver now comes from the key, never from the request | [ADR 0012](docs/adr/0012-rbac.md) · I26 |

### Every other decision, by area

<details>
<summary><strong>Engagement and scope</strong> (7)</summary>

| Decision | Why | Evidence |
|---|---|---|
| A fictional bank with **real public complaints** (CFPB) | Real text has the messiness a synthetic set lacks (multi-issue complaints, templates, prompt-like text) without any client data | [Data card](docs/data-card.md) · [ADR 0005](docs/adr/0005-datasets-from-cfpb-archive.md) |
| Discovery from reading **80 real complaints**, cited by ID | Pain points, sizing and the time study are grounded in evidence a client could check | [Pain points](docs/engagement/01-discovery/05-pain-points.md) |
| MoSCoW **"Won't"**: customer-facing UI, sending replies without a person, real payments | They carry the most risk and aren't needed to prove the loop; out of scope is written down, so it can't creep back in | [Scoping workshop](docs/engagement/02-scoping/10-scoping-workshop.md) |
| **Multilingual complaints deferred** (CR-001) | It needs a Dutch and German golden set with gold labels and new judge calibration: 2+ weeks that would have pushed Gate 4 past Week 6 | [CR-001](docs/engagement/02-scoping/15-change-control.md) |
| **No loosening a bar to fit a defect** (CR-002 deferred) | Below-bar metrics at Gate 2 were agent defects with known fixes; re-tune only after the fixes, with the sponsor | [CR-002](docs/engagement/02-scoping/15-change-control.md) |
| **Adjudicate labels rather than tune to them** (CR-005) | 20 of 47 savings cases mention no savings product; CFPB issue labels are chosen by consumers. Tuning to them would fit noise | [CR-005](docs/engagement/02-scoping/15-change-control.md) · I17 |
| Add a **case log and New complaint screen** to the console once the audit-trail gap was spotted | The console showed only pending approvals, so completed cases were invisible. Compliance needs a record of every case, decision and approver | [Runbook → Console](docs/runbook.md#the-console) |

</details>

<details>
<summary><strong>Agent design and safety</strong> (10)</summary>

| Decision | Why | Evidence |
|---|---|---|
| **LangGraph**, one node per step, `interrupt()` for the approval pause, Postgres checkpointer | Fixed step order, each step evaluable on its own, and a pause that survives restarts and scale-to-zero. A ReAct loop gives none of these | [ADR 0001](docs/adr/0001-langgraph.md) |
| **Deadline type and due date computed by rules**, not generated | Regulatory deadlines (15 business days vs 8 weeks) must be deterministic and testable | [Design → Policy rules](docs/design.md) |
| **Risk flags always escalate** (scam, vulnerability, out of scope, restricted account) | These cases need a person whatever the model thinks; routing them is code, not judgement | [Design](docs/design.md) · routing scenarios |
| **One tool contract**, called in-process by the agent and over MCP by everyone else | The guarantees live in the functions, so they hold on both paths; an MCP hop inside every case adds latency and a failure mode for no change in behaviour | [ADR 0009](docs/adr/0009-tools-in-process-and-over-mcp.md) |
| **Deterministic amount check** on every reply, with a cheap-model rewrite | Injected demands ("refund €5,000") were being restated in replies despite a prompt rule | [F7](docs/failure-modes.md) |
| **Tipping-off guard** for restricted accounts | A reply copied "Financial Crime team" from a policy into a customer letter | [F9](docs/failure-modes.md) |
| **Unverified-payment guard**: a refund amount must match a record or a policy, or the case escalates | An €89 refund "pending verification" was paid with no record behind it | [F11](docs/failure-modes.md) |
| **SQL newest-first, and score only the rows the agent sees** | A key transaction at row 21 of 22 was fetched but never shown to the model; the metric had been counting it as found | [F8](docs/failure-modes.md) |
| **Keep duplicate SQL column names** (`amount_eur_2`) | A join hid a bonus amount behind a deposit amount, and the payment guard then escalated a valid bonus | I22 |
| **Record F14 instead of hot-fixing it** in the last week | A remedy contradicted by its own rationale appeared once in three runs; the €200 gate already routes it to a reviewer, and an untested fix in Week 6 is riskier | [F14](docs/failure-modes.md) |

</details>

<details>
<summary><strong>Evaluation</strong> (8)</summary>

| Decision | Why | Evidence |
|---|---|---|
| **Golden set committed as a manifest only** (IDs, labels), narratives rebuilt locally | Reproducible without redistributing personal stories in a public repo | [ADR 0005](docs/adr/0005-datasets-from-cfpb-archive.md) |
| **20% holdout never runs in CI** | Guards against tuning to the CI split; the holdout agreed with CI at the baseline and after the Week 4 fixes | [Eval plan](docs/eval-plan.md) |
| **40 hand-written scenarios**, including adversarial ones (injection, €200 vs €201, missing records) | Golden cases rarely hit the €200 rule or attacks; scenarios have exact, deterministic expectations | [Scenario suite](evals/scenarios/) |
| **Judges calibrated against graded replies, with κ in the trust bar, and kept non-gating** | v1 groundedness agreed at κ 0.16. An untrusted judge must not block a PR, and its numbers are reported as indicative | [F12](docs/failure-modes.md) · [Calibration](docs/eval-plan.md#judges-and-calibration) |
| **Model-graded calibration labelled "not human"** | Human grades weren't available in time; mislabelling them would overstate the judges' trustworthiness | I18 · [grades](evals/human_grades/) |
| **A fixed 60-case dev slice for iteration**, full 240-case runs only at gates | Fast, cheap iterations without peeking at the full set every time | [ADR 0010](docs/adr/0010-cost-routing.md) |
| **Re-judge old runs with the new rubric** before comparing | Comparing a v1-judged run with a v2-judged run would compare the judges, not the agents | [`gate4.json`](results/gate4.json) |
| **Don't count a red CI run that measured nothing**; add a preflight and fail-fast | The first PR #1 run failed because secrets were missing, which proved nothing; the first frontier run errored on all 60 cases | I21 · I24 |

</details>

<details>
<summary><strong>Cost and models</strong> (7)</summary>

| Decision | Why | Evidence |
|---|---|---|
| **OpenRouter** as one OpenAI-compatible gateway, with the model set per node in config | Any model, exact per-call cost in the response, and a distilled vLLM model is just another base URL | [ADR 0003](docs/adr/0003-openrouter.md) |
| **A spend cap on every eval run**, and an estimate before and a report after each paid run | The whole engagement ran on a ~$40 model budget; overspend stops runs, not the project | [ADR 0010](docs/adr/0010-cost-routing.md) |
| **One all-frontier reference run** to anchor the cost target | "≤ 50% of frontier cost" needs a measured frontier, at equal quality, on the same cases | [`frontier-reference.json`](results/frontier-reference.json) |
| **Restate the Gate 4 cost target** against all-frontier (CR-003) | Triage was already cheap, so distillation alone could never halve cost against the Gate 2 baseline | [CR-003](docs/engagement/02-scoping/15-change-control.md) |
| Distillation targets: **CFPB labels for product and issue, the teacher model for flags and summary** | Train on ground truth where it exists; the teacher only where there is none. This is why the small model beat the teacher on issue labels | [Model card](docs/model-card.md) |
| **Price GPU time as a rented T4** although Colab was free | A free notebook would make self-hosting look free; the comparison must reflect what a bank would pay | [`models.distilled-colab.yaml`](config/models.distilled-colab.yaml) |
| **Train on Colab after GCP refused GPU quota**, and drop the Nemotron bake-off | A new project had zero GPU quota and the increase was refused; one candidate trained well beat two not trained at all | I23 · [ADR 0006](docs/adr/0006-distillation-model-and-compute.md) |

</details>

<details>
<summary><strong>Data, privacy and security</strong> (6)</summary>

| Decision | Why | Evidence |
|---|---|---|
| **Complaint narratives never committed**, never sent to the signal miner, never in screenshots | Public but personal stories; the repo carries IDs and labels only | [Data card](docs/data-card.md) |
| **Hosted databases hold only the 40 synthetic scenarios** (Neon for the demo, Lakebase for the port) | No CFPB text on third-party hosts; one provisioning script guarantees it | [ADR 0011](docs/adr/0011-live-demo-hosting.md) · `resolveloop.db.provision` |
| **Scrub every complaint before any model sees it** (emails, phones, URLs, long numbers) | Defence in depth on top of CFPB's own redaction | [Data card](docs/data-card.md) |
| **Local embeddings** (fastembed, bge-small) | No extra key or per-query cost, and retrieval keeps working when an API key hits its limit (which happened in Week 2) | [ADR 0007](docs/adr/0007-local-embeddings.md) |
| **API keys stored only as hashes**; new keys written once to gitignored files, never printed | A leaked database or log doesn't leak credentials | [ADR 0012](docs/adr/0012-rbac.md) |
| **Scrub the repo before going public** | Checked tracked files for secrets, personal data and narrative text, and the history for sensitive file types: none found | [Tasks → 6.5](docs/tasks.md) |

</details>

<details>
<summary><strong>Platform and deployment</strong> (8)</summary>

| Decision | Why | Evidence |
|---|---|---|
| **Arize AX** with OpenInference tracing | Every node and LLM call visible per case, and failing traces become scenarios; the ports use MLflow or AgentCore instead | [ADR 0004](docs/adr/0004-arize-ax.md) |
| **Postgres + pgvector** as the single store | One store with least-privilege roles for data, retrieval, checkpoints and approvals; a separate vector DB adds nothing at ~120 policy chunks | [ADR 0002](docs/adr/0002-postgres-pgvector.md) |
| **Cloud Run + Neon** for the live demo, not Cloud SQL | Scale to zero, pgvector, and $0 for a demo that is mostly idle; Cloud SQL's smallest instance is ~$10 a month | [ADR 0011](docs/adr/0011-live-demo-hosting.md) |
| **A dedicated build service account** rather than widening the default one | Least privilege: it can read the build source, push to one repository and write logs, nothing else | [`deploy/distill.sh`](deploy/distill.sh) |
| **Secrets in Secret Manager**, readable only by the runtime service account | No secrets in the image, environment files or CI logs | [`deploy/cloudrun.sh`](deploy/cloudrun.sh) |
| **Databricks:** MLflow scorers wrap the same checks; the SQL lookup becomes a **Unity Catalog function**; **Lakebase** is provisioned by the same code | Parity is only meaningful if the checks are identical. A governed function means the agent gets EXECUTE, never SELECT | [Databricks port](docs/ports/databricks.md) |
| **AWS:** the €200 rule as an **AgentCore Cedar policy**, a third independent layer at the gateway | Policy refuses the payment tool call itself, so a code change like PR #1 still can't move money | [AWS note](docs/ports/aws.md) |
| **NVIDIA:** rebuild the note when the **NeMo Agent Toolkit turned out to be end-of-life** | The original plan named it as the eval layer; building a client engagement on a retired tool would be a mistake to catch, not repeat | [NVIDIA note](docs/ports/nvidia.md) |

</details>

## What didn't work, and what's next

- **The distilled model failed the gate**, and it was the right call. The gate exists so that a cheaper model cannot quietly cost a vulnerable customer their escalation ([Gate 4](docs/engagement/04-optimization/40-gate4-review.md)).
- **Classification accuracy is below the bar** (product 0.69, issue 0.40 against 0.90 and 0.70), capped partly by labels the complaint text doesn't support. Next: adjudicate the golden labels (CR-005), then re-measure.
- **The judges are calibrated on model grades only** (I18). Next: 50 human grades before groundedness is reported to Compliance as final.
- **p95 latency is 14–15 s against a 10 s bar** (CR-002). Next: the sponsor decides whether 15 s is acceptable for a draft, or funds streaming and a parallel self-check.
- **One contradictory remedy (F14)** was caught by the gate and the scenario suite, not by a guard. Next: a deterministic promotion-conditions check.
- **No GPU quota on a new GCP project** (I23). Training moved to Colab; the Cloud Run GPU path is kept for a project that has quota.
- **Next for Ferrow:** a two-week handler-assist pilot that times real cases against the 43-minute baseline, then multilingual complaints (CR-001).

## How I built this

I scoped the engagement, wrote the plan, and made every decision in the log above, including which results to accept and which to reject. Most of the implementation was done with an AI coding agent (Claude Code) working under my direction, and every claim here is backed by committed results or CI runs that anyone can rerun.

## Run it locally

Needs Python 3.12 with `uv`, Node.js for the console, and Postgres 16 with pgvector (`docker compose up -d postgres`, or a local Postgres with pgvector installed).

```bash
cp .env.example .env          # OPENROUTER_API_KEY, ARIZE_SPACE_ID, ARIZE_API_KEY, RESOLVELOOP_API_KEY
uv sync
make data                     # CFPB narratives archive -> golden manifest + local datasets
make db-init seed ingest      # roles + schema + RLS, synthetic bank data, policy embeddings
make test
uv run python -m resolveloop.rbac seed-demo --out .env.users   # demo users; keys go to .env.users
(cd console && npm ci && npm run build)       # console, served at /console/
make serve                    # API on :8000; sign in with a key from .env.users
uv run python -m resolveloop.run --random     # one complaint end to end, no API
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

Hosted copies (Neon for the live demo, Lakebase for the Databricks port) are set up with `uv run python -m resolveloop.db.provision --admin-url <admin URL> --out .env.<name>`: the same roles, RLS schema, the 40 synthetic scenarios and the policy embeddings, and no CFPB text. Deploying and managing users: [runbook](docs/runbook.md). Databricks port: `uv sync --extra databricks`, then [`ports/databricks/`](ports/databricks/). The small model: [`distill/colab/train_and_serve.ipynb`](distill/colab/train_and_serve.ipynb).

## Documentation

| Stage | Documents |
|---|---|
| Discovery and scoping | [Engagement brief](docs/engagement-brief.md) · [Engagement pack](docs/engagement/) · [Client journey](docs/client-journey.md) |
| Evidence | [FDE listings evidence table](docs/evidence/evidence_table.md) · [Dataset stats](data/cfpb/stats.json) |
| Spec | [Requirements](docs/requirements.md) · [Design and threat model](docs/design.md) · [Task plan](docs/tasks.md) · [ADRs](docs/adr/) · [Ferrow policy pack](data/policies/) |
| Build | [API reference](docs/api.md) · [Data card](docs/data-card.md) · [Eval plan](docs/eval-plan.md) |
| Harden | [Failure modes](docs/failure-modes.md) · [Gate 3 review](docs/engagement/03-hardening/30-gate3-review.md) |
| Optimize | [Model card](docs/model-card.md) · [Gate 4 review](docs/engagement/04-optimization/40-gate4-review.md) |
| Running the engagement | [Weekly status](docs/status/) · [RAID log](docs/engagement/02-scoping/14-raid-log.md) · [Change control](docs/engagement/02-scoping/15-change-control.md) |
| Handover | [Runbook](docs/runbook.md) · [Closeout](docs/closeout.md) · [Databricks port](docs/ports/databricks.md) · [AWS note](docs/ports/aws.md) · [NVIDIA note](docs/ports/nvidia.md) |

## Data and privacy

- **Complaints** come from the public CFPB complaint database, already redacted by CFPB and rebranded for Ferrow. The repo commits only IDs and labels. Narratives stay local or in a private bucket, and the live demo holds only the 40 synthetic scenarios written for this project.
- **Everything about Ferrow is fictional:** the bank, its people, policies, customers, accounts and sign-offs.
