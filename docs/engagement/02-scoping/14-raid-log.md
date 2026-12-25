# 14 · RAID log

> Fictional engagement. A living log of risks, assumptions, issues and dependencies, reviewed in every Friday [status update](../../status/). Status as of mid Week 2.

## Risks

| ID | Risk | L | I | Mitigation | Owner | Status |
|---|---|---|---|---|---|---|
| R1 | Agent applies the law a complaint cites (US EFTA, Reg E, FCRA) instead of Ferrow policy | M | H | Policy-only retrieval corpus; US-law scenarios in the suite | FDE | Open |
| R2 | Prompt injection via complaint text | M | H | Complaint text treated as data; deterministic gate; injection scenarios | FDE | Open |
| R3 | Refund executed without approval | L | VH | Gate in code; zero-violation metric blocks CI | FDE / Priya | Open |
| R4 | Judges overfit to their own rubric | M | M | 50 human grades; holdout outside CI; re-check every 2 weeks | FDE / Tom | Open |
| R5 | Scope sprawl across three platform ports | H | M | One deep port; others one page; change control | FDE / Ines | Open |
| R6 | Model cost too high at Ferrow's volume | M | H | Cost-aware routing (ADR 0010, CR-003); spend guard on every eval run; cost per case from Gate 2; distil triage in Week 5 (tried: no saving at Ferrow's volume, [model card](../../model-card.md)) | FDE / Elena | Mitigated |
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
| I4 | OpenRouter key hit its per-key spend limit ($50) in Week 2 | No model calls: first live trace and smoke test blocked | Limit raised (per-key limits count lifetime spend, so set to $90 for $40 of new credit); cost-aware routing (ADR 0010) | Project owner | **Closed** |
| I5 | First live runs: SQL validator rejected `AND`/`OR` (sqlglot models them as functions) | Every lookup with a compound WHERE failed | Operators excluded from the function allow-list; real calls still checked; regression tests added | FDE | **Closed** |
| I6 | First live runs: Haiku 5.5 spent the whole output cap on hidden reasoning | Structured outputs truncated | Reasoning disabled for triage/SQL/decide, low effort for respond and judges (per-node config) | FDE | **Closed** |
| I7 | Synthetic data: fee amount picked at random when the first amount in the text was the payment | Agent correctly escalated on a €59 vs €15 mismatch | Fee taken from the narrative; card and loan accounts get 12 months of on-time repayments | FDE | **Closed** |
| I8 | Rebranding erased payment-app names, the only product cue for wallet complaints | Product accuracy 60% on the smoke run | Payment apps become "Ferrow Pay"; manifest unchanged | FDE | **Closed** |
| I9 | Baseline: decide escalates 233 of 235 golden cases, including 38 of the 40 with no flag | The €200 pause never fires on golden cases; escalation recall is meaningless | Week 4: tighten the escalation rule in decide, add an escalation-precision diagnostic, re-check triage flags | FDE | Open |
| I10 | Baseline: the SQL step is not given the received date, so it guesses the year | SQL correctness 0.589; 9 of the 15 failed scenarios | Week 4: pass the received date and today's date to investigate | FDE | Open |
| I11 | Baseline: the groundedness judge is not shown the response deadline, and flags the ombudsman sentence its rubric excludes | Groundedness understated by an unknown amount | Week 4: add the deadline to the judge evidence block; calibrate against Tom's 50 grades | FDE | Open |
| I12 | The CI gate blocks on the bar, but the baseline is below it on 8 metrics; one case in the 40-case slice is 2.5 points | Every PR would fail, good or bad | Week 4: block on hard constraints and on regressions against main; make the tolerance account for noise | FDE | Open |
| I13 | Rebranding missed respondent-name variants ("CitiBanks", "Sofi Bank", "TD bank", "MoneyGram") | Real firm names in narratives; complaints that look like another firm's get flagged `out_of_scope` | A second rebranding pass uses each row's CFPB respondent name; narratives rebuilt (50 of 240 CI changed, manifest byte-identical); tests added | FDE | **Closed** |
| I14 | Policy retrieval let one close policy fill all five slots (an APP-scam complaint got five sections of FP-FR-01, none of FP-FR-02) | Replies can't cite the policy that governs the case | At most 2 sections per policy; triage flags added to the search query in the policy pack's own words | FDE | **Closed** |
| I15 | Hidden reasoning still uses up the output cap on respond (900) and the judge (1,500) | 3 of 60 cases errored in one dev run | Caps raised to 1,400 and 2,500; billing is per token used, so the cost is unchanged | FDE | **Closed** |
| I16 | Noise floor measured: two identical dev runs (60 cases) differ by up to 7.5 points (tool calls) and 4 points (issue, deadline, SQL) | Small iteration-to-iteration changes are not evidence | CR-004 noise-aware tolerance; decisions taken on scenarios (deterministic checks) and full runs | FDE | **Closed** |
| I17 | CFPB issue labels often contradict the narrative (consumer-chosen category) | Issue accuracy ceiling well below the 0.70 bar against raw labels | CR-005 extended to issue labels | Sponsor | Open |
| I18 | Judges fail calibration (quality ρ 0.56, groundedness κ 0.16 at v1); grades come from a model, not a person | Groundedness and quality can't be reported to Compliance as final | Rubric v2; κ in the trust bar; judges non-gating (CR-004); human grades and an out-of-sample check still to do | FDE / Tom | Open |
| I19 | A sub-€200 refund with no supporting record was paid automatically | Money paid on an unverified claim | Evidence guard before the gate (F11); escalates instead | FDE | **Closed** |
| I20 | The eval measured the €200 rule with the agent's own constant, and dropped ledger-blocked payments as errors | A threshold regression would have passed CI | Decoupled (F13); verified with the planted regression locally | FDE | **Closed** |
| I21 | PR #1's first eval-gate run went red with every case errored: the repository had no Actions secrets, so the key was empty and nothing was measured | A red that proved nothing; not counted as Gate 3 evidence | Preflight step fails fast with a clear error when the key is missing; secrets set as repository Actions secrets; [re-run measured](https://github.com/arushiguptacontact-sudo/ResolveLoop/actions/runs/50521979064) | Project owner / FDE | **Closed** |
| I22 | A SQL join with two `amount_eur` columns kept only the last (dict rows) | A bonus amount was hidden behind a deposit amount; the payment guard then escalated a valid bonus | Duplicate column names are kept (`amount_eur_2`); tests added | FDE | **Closed** |
| I23 | Google refused GPU quota for the new GCP project (Cloud Run L4 and Compute Engine GPUs at 0; increase refused for "not enough usage history") | Planned Cloud Run L4 training and serving impossible | Trained and served on a free Colab T4; cost priced as a rented T4 ($0.54/h); Cloud Run path kept for later ([ADR 0006](../../adr/0006-distillation-model-and-compute.md)) | Project owner / FDE | **Closed** (worked around) |
| I24 | The first all-frontier reference run errored on every case: Sonnet 5.5 on OpenRouter refuses requests with reasoning disabled | 60 cases, no measurement; spend lost on errors | Frontier profile uses low reasoning effort; the eval stops after 5 identical errors at the start (`FAIL_FAST_N`) | FDE | **Closed** |
| I25 | Distilled triage missed `vulnerability` (limited English) and `out_of_scope` flags in two scenarios | A vulnerable customer reached an automatic €2.50 payment; escalation recall 0.80 | Gate 4 blocked the model; Balanced stays in production; deterministic vulnerability backstop proposed for any triage model | FDE / Priya | Open (next phase) |
| I26 | One shared API key; the approver's name was free text | Anyone with the key could record a named approver, or approve their own filing (FP-RM-01 §2) | RBAC: per-user keys (hashed), handler / approver / auditor roles, four-eyes enforced by the API and the ledger ([ADR 0012](../../adr/0012-rbac.md)); verified on the live URL | FDE / Priya | **Closed** |
| I27 | Opening a case on the live URL returned 500 after idle periods | Neon suspends after ~5 idle minutes and drops open connections; the checkpointer pool handed out a dead one (`AdminShutdown`), so the first case opened after a quiet spell failed. Found while testing the console redesign | Pool now checks each connection on checkout and retires idle ones after 120 s (`api/main.py`); live in revision 00006 (w6-6, 25 Dec); to confirm after the next idle spell (over 5 min) | FDE | **Fixed, confirming** |

## Dependencies

| ID | Dependency | Needed by | Owner | Status |
|---|---|---|---|---|
| D1 | OpenRouter key | W1 (smoke test, miner extraction) | FDE | **Done** ($40 credit, Balanced routing) |
| D2 | Arize AX space and API key | W2 (first trace) | FDE | **Done** (exporter registers) |
| D3 | Read-only DB role (stand-in: local Postgres 16 + pgvector) | W2 D1 | Jonas | **Done** (RLS-scoped role, ADR 0008) |
| D4 | Cloud project (GCP, europe-west4) with budget alert, plus hosted Postgres | W2 | Jonas | **Done** Week 6: Cloud Run `resolveloop-api` live, secrets in Secret Manager, Neon Postgres (Frankfurt) with scenario data only. No GPU quota (I23). The billing budget alert is the project owner's to set (runbook) |
| D5 | 50 graded replies | W3 | Tom | Planned |
| D6 | Databricks workspace for the port | W6 | FDE | **Done** (Free Edition; [port](../../ports/databricks.md)) |
