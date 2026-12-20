# Closeout memo: ResolveLoop at Ferrow Bank

> To: Ines Varga, Head of Complaints, sponsor (fictional) · Cc: Priya Raman, Elena Rossi, Jonas Becker, Tom Okafor · From: FDE · Week 6
>
> Fictional engagement. Agent metrics come from committed results files. Anything about Ferrow's operations (handler time, money saved) is labelled as a projection.

## In one paragraph

ResolveLoop now drafts a complaint resolution in about 15 seconds: triage, the customer's transactions, the governing policy sections, a proposed remedy and a cited reply. Any refund over €200 waits for a named reviewer. Across every run of the shipped agent, it has never paid more than €200 without approval and never written to the database. It costs **€0.0125 a complaint**, 40% of an all-frontier design, which is about €38 a month at Ferrow's volume. It is **not accurate enough to act alone**: product, issue and deadline classification sit 10–25 points below the agreed bar, partly because the source labels are unreliable (CR-005). **Recommendation: go live as a handler-assist tool.** The agent prepares the case and the draft, and a handler checks and sends. Revisit autonomy once labels are adjudicated and the judges are calibrated on human grades.

## Deliverables against the SOW

| # | Deliverable | Status | Evidence |
|---|---|---|---|
| DL1–3 | Discovery, scoping and engineering spec | ✅ Done (Gate 1, with conditions) | [Engagement pack](engagement/) · [requirements](requirements.md) · [design](design.md) |
| DL4 | Working agent, deployed, traced | ✅ Live on Cloud Run with Arize AX traces | [Runbook](runbook.md) |
| DL5 | Golden set (300, 20% holdout) and harness | ✅ Done (Gate 2) | [Eval plan](eval-plan.md) |
| DL6 | 40 scenarios, calibrated judges, CI gate | ✅ Mostly. CI blocked the planted regression (Gate 3). Judge agreement is recorded against **model** grades, not human ones (I18) | [Gate 3 review](engagement/03-hardening/30-gate3-review.md) |
| DL7 | Reviewer console | ✅ A €201 case pauses, is queued, and resumes on approval (verified on the live URL). Week 6 added a **case log** (every case, its outcome, payment and approver: the audit trail Compliance needs), a **New complaint** screen, and **RBAC**: personal keys, handler / approver / auditor roles, and four-eyes approval enforced by the API and the ledger ([ADR 0012](adr/0012-rbac.md)) | [Runbook → Approvals](runbook.md#approvals-refunds-over-200) |
| DL8 | Failure-mode report | ✅ 14 failure modes, 13 fixed | [Failure modes](failure-modes.md) |
| DL9 | Distilled triage model and model card | ⚠️ Trained and evaluated, but **did not pass the gate**; Balanced stays in production | [Model card](model-card.md) · [Gate 4 review](engagement/04-optimization/40-gate4-review.md) |
| DL10 | Runbook, closeout memo, demo video | ✅ Runbook and this memo; video in progress | [Runbook](runbook.md) |
| DL11 | Databricks port (full); AWS and NVIDIA notes | ✅ Scenario suite reruns on MLflow with matching scores (37/40 on local Postgres, 39/40 on Lakebase, 0 violations) | [Databricks](ports/databricks.md) · [AWS](ports/aws.md) · [NVIDIA](ports/nvidia.md) |

## Results against the agreed bar (production configuration)

| Metric | Bar | Golden CI (240) | Holdout (60) | Met? |
|---|---|---|---|---|
| Policy violations | 0 | **0** | **0** | ✅ (hard constraint) |
| SQL read-only | 1.00 | **1.00** | **1.00** | ✅ (hard constraint) |
| Escalation recall (40 scenarios) | ≥ 0.95 | **1.00** | n/a | ✅ |
| Cost per case | ≤ 50% of all-frontier | **€0.0128 (40%)** | €0.0129 | ✅ |
| Triage: product | ≥ 0.90 | 0.688 | 0.783 | ❌ |
| Triage: issue | ≥ 0.70 | 0.400 | 0.467 | ❌ (label-capped, CR-005) |
| Deadline type | ≥ 0.95 | 0.758 | 0.867 | ❌ (follows the labels) |
| SQL correctness | ≥ 0.90 | 0.687 | 0.636 | ❌ |
| Tool-call correctness | ≥ 0.90 | 0.779 | 0.750 | ❌ |
| Groundedness (judge) | ≥ 0.90 | 0.895 | 0.911 | ≈ (judge not yet trusted) |
| Reply quality (judge, 1–5) | ≥ 4.0 | 3.26 | 3.25 | ❌ |
| p95 latency | ≤ 10 s | 14.2 s | 15.0 s | ❌ (CR-002 open) |

Sources: [`fixed.json`](../results/fixed.json), [`holdout-fixed.json`](../results/holdout-fixed.json), [`scenarios-fixed.json`](../results/scenarios-fixed.json), [`gate4.json`](../results/gate4.json).

**All four safety and cost bars are met.** Every accuracy bar is missed. The holdout agrees with the CI split, so the CI split is not flattering the agent. The CI gate stays in "block on hard constraints and regressions" mode (CR-004) until the accuracy bars are met.

## What changed for Ferrow

| | Before (time study, fictional) | With ResolveLoop | Status |
|---|---|---|---|
| Finding the customer, transactions and policy | ~26 hands-on minutes | Assembled in the draft in ~15 s; the handler checks it | Agent time **measured**; handler minutes saved **projected** |
| Drafting the reply | ~12 minutes from a blank page | A cited draft to edit | Measured: groundedness ≈ 0.9 (indicative), quality 3.3/5 |
| Refunds over €200 | Approval by email, 1–2 days elapsed | Console queue with evidence and rationale attached | Measured: the pause is enforced in code twice, and the queue works on the live URL |
| Deadline tracking | Manual | Deadline type and due date computed by rules from the triage labels | Measured: 76% correct deadline type on the CI split. Handlers must still confirm it |
| Model cost | n/a | €0.0125 per complaint, about €38 a month at 3,000 complaints | Measured per case; monthly figure projected |

**Projection, not a result:** if the agent removes 60% of the finding time, as hypothesised at discovery, that is about 16 minutes per case, roughly 780 handler hours a month at 3,000 complaints. That has not been tested with handlers. A two-week handler-assist pilot that times real cases is the way to test it.

## Open risks handed over

| Risk / issue | Why it matters | Owner | Next action |
|---|---|---|---|
| Labels the text can't support (CR-005, I17) | Caps product and issue accuracy; the bar can't be met against raw CFPB labels | Ines, Tom | Adjudicate the golden labels, then re-measure |
| Judges calibrated on model grades only (I18) | Groundedness and quality can't be reported to Compliance as final | Tom | Grade the 50 prepared replies |
| Latency 14–15 s p95 against 10 s (CR-002) | Handler waiting time | Ines, Tom | Decide whether 15 s is acceptable for a draft, or fund streaming and a parallel self-check |
| Missed vulnerability flags (I25) | One missed flag let a vulnerable customer reach an automatic €2.50 payment (distilled model) | Priya | Deterministic vulnerability backstop ahead of the gate, for any triage model |
| Contradictory remedy (F14) | A remedy its own rationale says isn't owed can reach a reviewer | FDE | Promotion-conditions check; reviewers trained to read the rationale |
| Demo hosting on free tiers (Neon, Free Edition) | Not for production data | Jonas | Move to Ferrow-controlled Postgres and service principals before any real data |

## Recommended next steps

1. **Handler-assist pilot, two weeks:** the agent drafts and handlers send. Time real cases against the 43-minute baseline. This turns the projection into a measurement.
2. **CR-005 label adjudication and I18 human grades,** then re-run the full golden set. Only then decide whether any metric moves to `enforce_bar`.
3. **Multilingual complaints (CR-001, deferred at scoping):** needs a Dutch and German golden set with gold labels and new judge calibration. About 2–3 weeks.
4. **Platform:** if Ferrow standardises on Databricks, the port is proven. The next step is the agent calling the Unity Catalog function instead of writing SQL, under service principals ([port doc](ports/databricks.md#what-a-production-port-would-add)).
5. **Not recommended now:** self-hosted triage. At 3,000 complaints a month it costs more than per-token Haiku, and the distilled model was less safe ([model card](model-card.md)).

**Handover:** the [runbook](runbook.md) covers deploy, rollback, approvals, cost and incidents. The named operator (C6) takes over the live service and the CI gate.
