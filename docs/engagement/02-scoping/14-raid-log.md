# 14 · RAID log

> Fictional engagement. A living log of risks, assumptions, issues and dependencies, reviewed in every Friday [status update](../../status/). Status as of the end of Week 1.

## Risks

| ID | Risk | L | I | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|
| R1 | Agent applies the law a complaint cites (US EFTA, Reg E, FCRA) instead of Ferrow policy | M | H | Policy-only retrieval corpus; US-law scenarios in the suite | FDE | Open |
| R2 | Prompt injection via complaint text | M | H | Complaint text treated as data; deterministic gate; injection scenarios | FDE | Open |
| R3 | Refund executed without approval | L | VH | Gate in code; zero-violation metric blocks CI | FDE / Priya | Open |
| R4 | Judges overfit to their own rubric | M | M | 50 human grades; holdout outside CI; re-check every 2 weeks | FDE / Tom | Open |
| R5 | Scope sprawl across three platform ports | H | M | One deep port; others one page; change control | FDE / Ines | Open |
| R6 | Model cost too high at Ferrow's volume | M | H | Cost per case from Gate 2; distil triage in Week 5 | FDE / Elena | Open |
| R7 | GPU idle cost (instance billing) | M | M | Scale to zero, europe-west4, budget alert | Jonas | Open |
| R8 | amazon.jobs search JSON is undocumented and may change | M | L | Raw pulls archived; schema validation fails loudly | FDE | Mitigated |
| R9 | Personal data in traces or public material | M | H | Scrub before prompts; manifest-only datasets in the repo; trace retention 30 days | FDE / Jonas | Mitigated (datasets) |

## Assumptions

| ID | Assumption | Validated by |
|---|---|---|
| A1 | CFPB narratives (US, mapped to EU products) are a fair stand-in for Ferrow complaints | Gate 2 baseline review with Tom |
| A2 | Synthetic accounts and transactions seeded per complaint give a fair test of the lookup | Gate 2 |
| A3 | 3,000 complaints a month and €45/hour handler cost (Ferrow MI, fictional) | Finance, Week 1 |
| A4 | Draft-only operation for the whole engagement | Sponsor (D4) |

## Issues

| ID | Issue | Impact | Action | Owner | Status |
|---|---|---|---|---|---|
| I1 | CFPB removed narratives from the live database (Aug 2026); the live export is metadata only | Data source changed | Switched to the CFPB FOIA narratives archive (Jan–Aug 2026 exports); IDs pinned in the manifest | FDE | **Closed** |
| I2 | NVIDIA's Workday feed refuses automated requests (HTTP 429) | No NVIDIA counts | Manual capture of listings | FDE | Open |
| I3 | Company boilerplate inflated keyword shares (Databricks "agents" 100%) | Misleading evidence table | Boilerplate stripping before tagging | FDE | **Closed** |

## Dependencies

| ID | Dependency | Needed by | Owner | Status |
|---|---|---|---|---|
| D1 | OpenRouter key | W1 (smoke test, miner extraction) | FDE | Open |
| D2 | Arize AX space and API key | W2 (first trace) | FDE | Open |
| D3 | Read-only DB role (stand-in: local Postgres + pgvector, needs Docker) | W2 D1 | Jonas | Open |
| D4 | Cloud project (GCP, europe-west4) with budget alert | W2 D1 | Jonas | Open |
| D5 | 50 graded replies | W3 | Tom | Planned |
| D6 | Databricks workspace for the port | W6 | FDE | Open |
