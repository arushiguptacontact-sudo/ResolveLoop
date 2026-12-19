# Ferrow Bank engagement pack

> **Fictional engagement.** Ferrow Bank, its people, quotes, volumes and sign-offs are invented for a portfolio project. Complaint facts are drawn from the public CFPB complaint database and cited by complaint ID. Raw narratives aren't reproduced.

This folder is the paper trail of the engagement, in the order a real one produces it. Read it top to bottom to follow the engagement from first contact to a signed-off scope.

## 1. Discovery (Week 1, days 1–2)

| # | Document | Purpose | Status |
|---|---|---|---|
| 00 | [Account research](01-discovery/00-account-research.md) | Pre-engagement: what the vendor platforms ship and what their FDEs are hired to do | Done (LLM skill column pending an OpenRouter key) |
| 01 | [Kickoff](01-discovery/01-kickoff.md) | Objectives, cadence, gates, access requests | Done |
| 02 | [Stakeholders and RACI](01-discovery/02-stakeholders.md) | Who cares about what, and who decides | Done |
| 03 | [Interview guide](01-discovery/03-interview-guide.md) and [interview notes](01-discovery/interviews/) | What we asked and what we heard | Done (5 interviews) |
| 04 | [Current state](01-discovery/04-current-state.md) | Today's case flow and where handler time goes | Done |
| 05 | [Pain points and sizing](01-discovery/05-pain-points.md) | Ranked problems with evidence | Done |
| 06 | [Data and systems](01-discovery/06-data-and-systems.md) | What data exists, who owns it, how sensitive it is | Done |
| 07 | [Constraints and risks](01-discovery/07-constraints-and-risks.md) | Regulatory and operating limits | Done (Compliance to confirm) |
| 08 | [Discovery readout](01-discovery/08-discovery-readout.md) | Playback to the sponsor, go/no-go to scoping | **Go** |

## 2. Scoping (Week 1, days 3–5)

| # | Document | Purpose | Status |
|---|---|---|---|
| 10 | [Scoping workshop](02-scoping/10-scoping-workshop.md) | Priorities (MoSCoW) and decisions made in the room | Done |
| 11 | [Solution proposal](02-scoping/11-solution-proposal.md) | Options, recommendation, phased plan | Done: option C |
| 12 | [Statement of work](02-scoping/12-statement-of-work.md) | Deliverables, acceptance criteria, responsibilities | v1.0 |
| 13 | [Success criteria](02-scoping/13-success-criteria.md) | The eval bar, in business and technical terms | Agreed · [`bar.yaml`](../../evals/bar.yaml) |
| 14 | [RAID log](02-scoping/14-raid-log.md) | Risks, assumptions, issues, dependencies | Live |
| 15 | [Change control](02-scoping/15-change-control.md) | How scope changes are requested and decided | Live (CR-001 deferred) |
| 16 | [Gate 1 sign-off](02-scoping/16-gate1-signoff.md) | Sponsor sign-off of scope and bar | **Passed with conditions** |

The engineering companions to the scoping pack are [requirements](../requirements.md), [design and threat model](../design.md), [task plan](../tasks.md) and the [ADRs](../adr/). The client's-eye summary of the whole engagement is [docs/client-journey.md](../client-journey.md).

## 3. Hardening (Week 4)

| # | Document |
|---|---|
| 30 | [Gate 3 review: CI blocks a seeded regression](03-hardening/30-gate3-review.md) |

## 4. Optimization (Week 5)

| # | Document |
|---|---|
| 40 | [Gate 4 review: small-model triage through the same gate](04-optimization/40-gate4-review.md) |
