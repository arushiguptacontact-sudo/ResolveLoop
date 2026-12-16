# 12 · Statement of work

> Fictional engagement. Ferrow Bank, its people and the sign-off are invented. This SOW-style agreement defines what the engagement delivers and how acceptance is decided. It is a portfolio artefact, not a contract.

| | |
|---|---|
| **Client** | Ferrow Bank (fictional), Complaints |
| **Sponsor** | Ines Varga, Head of Complaints |
| **Delivery** | Forward deployed engineer (FDE) |
| **Duration** | 6 weeks, 5 gates |
| **Version** | 1.0, agreed at Gate 1 ([sign-off](16-gate1-signoff.md)) |

## 1. Objectives

1. Every complaint is triaged on arrival with the correct deadline type.
2. Handlers receive an investigated case: evidence, policy, proposed remedy and a cited draft.
3. No refund over €200 without human approval, enforced in code.
4. Quality, safety, latency and cost are measured against an agreed bar, and regressions are blocked automatically.
5. A cheaper triage model is evaluated against the same bar.
6. Ferrow can run the system without the FDE.

## 2. Deliverables and acceptance criteria

| # | Deliverable | Gate | Acceptance criteria |
|---|---|---|---|
| DL1 | Discovery pack and engagement brief | n/a | Readout held; go decision recorded |
| DL2 | Scoping pack: proposal, SOW, success criteria, RAID, change control | 1 | Signed off by the sponsor; Compliance agrees the compliance metrics |
| DL3 | Engineering spec: requirements, design incl. threat model, task plan | 1 | Compliance has reviewed the threat model and gate design |
| DL4 | Working agent, deployed, traced: triage, investigate, decide, gate, respond | 2 | One live URL; every step visible as a trace span; read-only DB role in use |
| DL5 | Golden set (300, 20% holdout) and evaluation harness | 2 | Every metric in the [success criteria](13-success-criteria.md) has a recorded baseline |
| DL6 | Scenario suite (40 incl. adversarial), calibrated judges, CI gate | 3 | CI fails on a planted regression and passes when it's reverted; judge agreement with human grades recorded |
| DL7 | Reviewer console for approvals | 3 | A €201 case pauses, appears in the console, and approve/deny resumes it |
| DL8 | Failure-mode report | 3 | Each failure cluster has an example, a fix, before/after scores and a scenario |
| DL9 | Distilled triage model and model card | 4 | Passes the same gate; cost and latency compared with the frontier model on the same set |
| DL10 | Runbook, closeout memo, demo video | 5 | Operator can deploy, roll back and approve refunds from the runbook alone |
| DL11 | Platform port: Databricks (full); AWS and NVIDIA (one page each) | 5 | Scenario suite reruns on MLflow with comparable scores |

## 3. Client responsibilities and dependencies

| # | Ferrow provides | By | Owner |
|---|---|---|---|
| C1 | Complaint sample and policies (stand-ins agreed: CFPB archive, Ferrow policy pack) | W1 | Tom, Priya |
| C2 | Read-only database role in the test environment | W2 D1 | Jonas |
| C3 | Cloud project with a budget alert | W2 D1 | Jonas |
| C4 | 50 graded replies for judge calibration | W3 | Tom |
| C5 | Decisions at each gate within 2 business days | Each gate | Ines |
| C6 | A named operator for handover | W6 | Ines |

## 4. Assumptions

- Stand-in data is representative enough for the evaluation to be meaningful (tested at Gate 2).
- Model access via OpenRouter and tracing via Arize AX are acceptable to Data & Platform ([ADR 0003](../../adr/0003-openrouter.md), [ADR 0004](../../adr/0004-arize-ax.md)).
- Draft-only operation: nothing is sent to customers by the system.

## 5. Out of scope

Real payments or core-banking writes; customer authentication beyond an API key; customer-facing UI; multilingual complaints; multi-region or high-availability deployment; fine-tuning any step other than triage; production data.

## 6. Change control

Any change to scope, deliverables, acceptance criteria or the bar goes through a change request ([15-change-control.md](15-change-control.md)), is decided by the sponsor (with Compliance for compliance metrics), and is recorded in the RAID log.
