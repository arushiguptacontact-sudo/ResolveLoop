# Client journey: Ferrow Bank

> **Fictional engagement.** Ferrow Bank and its people are invented. Each row is filled in when its gate closes, with links to the real evidence in this repo (documents, pull requests, results files, traces).

This is the engagement from the client's side: what Ferrow Bank saw, gave, decided and received at each stage. It answers "walk me through a deployment" in one page.

## Cast

| Stakeholder | Role in the engagement |
|---|---|
| Ines Varga, Head of Complaints | Sponsor: signs off scope, the eval bar, the model swap and handover |
| Tom Okafor, Complaints Team Lead | Voice of the handlers, grades the 50 calibration replies |
| Priya Raman, Compliance & Risk | Owns DISP deadlines and the €200 approval rule, can veto |
| Jonas Becker, Data & Platform | Owns account data and the cloud project |
| Elena Rossi, Finance | Owns the cost-per-case target |

Details: [stakeholders and RACI](engagement/01-discovery/02-stakeholders.md).

## Journey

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

| # | Stage | What the client experiences | What the client provides | What the client decides | What the client receives | Gate | Evidence |
|---|---|---|---|---|---|---|---|
| 1 | Discovery (W1 D1–2) | Kickoff, five stakeholder interviews, case-flow walkthrough, discovery readout | Sample complaints, policies, SLA figures, access | Confirms problem statement, go to scoping | [Discovery pack](engagement/README.md#1-discovery-week-1-days-12), [engagement brief](engagement-brief.md) | n/a | [Readout: go](engagement/01-discovery/08-discovery-readout.md) · [80-complaint read-through](engagement/01-discovery/05-pain-points.md) |
| 2 | Scoping and eval bar (W1 D3–5) | Scoping workshop, proposal review | Priorities, success criteria, the €200 limit, client responsibilities | **Signs off SOW, success criteria, out of scope** | [Scoping pack](engagement/README.md#2-scoping-week-1-days-35): proposal, SOW, success criteria, RAID, change control | Gate 1 | [Gate 1: passed with conditions](engagement/02-scoping/16-gate1-signoff.md) · [`bar.yaml`](../evals/bar.yaml) |
| 3 | First working slice (W2) | Sees one complaint flow end to end, live | Read-only data, cloud project | "Keep going" | First trace (Arize AX); live URL waits on the cloud project (D4) | n/a | [ADR 0008: RLS-scoped read-only role](adr/0008-customer-scoping-with-rls.md) · [API](api.md) · live URL *pending* |
| 4 | Build out and baseline (W2–3) | Demo of the full flow including the approval pause | 50 hand-graded replies (scheduled for W4 judge calibration) | **Accepts the honest baseline**: below the bar on 8 of 12 metrics, zero policy violations | Baseline scorecard, reviewer console | Gate 2 | [Baseline scorecard](eval-plan.md#baseline-gate-2-recorded-19-dec-2026) · [`baseline.json`](../results/baseline.json) · [Status W2–3](status/2026-wk2-3.md) |
| 5 | Hardening (W4) | Failure-mode review | Feedback on failure clusters; label adjudication (CR-005); 50 graded replies | Approves fixes and the CI gate rules (CR-004) | Failure-mode report, reviewer console, CI gate | Gate 3 | [Failure modes](failure-modes.md) · [CR-004](engagement/02-scoping/15-change-control.md) · [Gate 3 review](engagement/03-hardening/30-gate3-review.md) · [seeded-regression PR #1](https://github.com/arushiguptacontact-sudo/ResolveLoop/pull/1): blocked |
| 6 | Optimization (W5) | Raises "too expensive at our volume" | Volume and cost targets | **Keeps Haiku triage (Balanced)**: the distilled model failed the gate on quality, and saves nothing at 3,000 complaints a month | Quality, latency and cost table, model card, break-even volume for self-hosting | Gate 4 (distilled model not passed; cost target met by routing) | [Model card](model-card.md) · [Gate 4 review](engagement/04-optimization/40-gate4-review.md) · [`gate4.json`](../results/gate4.json) |
| 7 | Handover and expansion (W6) | Runs it without the FDE: live URL, console, runbook | A named operator | **Accepts handover as a handler-assist tool**, not autonomous; next steps: a pilot, then label adjudication, then multilingual | Live URL, runbook, closeout memo, Databricks port (matching scores), AWS and NVIDIA notes | Gate 5 (demo video pending) | [Closeout](closeout.md) · [Runbook](runbook.md) · [Databricks port](ports/databricks.md) |

## Running touchpoint

Weekly status updates, every Friday: [docs/status/](status/).

## What changed for the client

| | Before | After | Status |
|---|---|---|---|
| Time to assemble a case (triage, transactions, policy, draft) | ~38 hands-on minutes (time study, fictional) | ~15 s for the agent, then the handler checks it | Agent time **measured**; handler minutes saved **projected** (about 16 a case if 60% of finding time goes) |
| Refunds over €200 | Email approvals, 1–2 days elapsed | Console queue with evidence attached; enforced twice in code | **Measured**: 0 unapproved payments in every shipped run |
| Deadline type | Manual | Computed from triage labels | **Measured**: 76% correct on the CI split. Not reliable enough to drop the handler check |
| Cost | n/a | €0.0125 a complaint, about €38 a month at 3,000 | Per case **measured**, monthly **projected** |

Detail and the open risks: [closeout memo](closeout.md).
