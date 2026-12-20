# Task plan

> Ordered tasks, each mapped to a gate and a SOW deliverable (DL). ✅ done · ⬜ to do.

## Week 1: Discover (Gate 1)

| # | Task | DL | Status |
|---|---|---|---|
| 1.1 | Repo, uv, ruff, pytest, CI, pre-commit, `.env.example`, docker-compose | n/a | ✅ |
| 1.2 | `llm.py` model factory (OpenRouter / vLLM) + Arize tracing + smoke test | DL4 | ✅ (smoke test needs keys) |
| 1.3 | Signal miner: feeds, boilerplate stripping, extraction, evidence table, weekly job | DL1 | ✅ (LLM column and NVIDIA manual input pending) |
| 1.4 | CFPB narratives archive download; US→EU taxonomy; golden manifest (300, 20% holdout) | DL5 | ✅ |
| 1.5 | Discovery pack 00–08 + engagement brief + client journey | DL1 | ✅ |
| 1.6 | Scoping pack 10–16 + `evals/bar.yaml` + bar checker | DL2 | ✅ |
| 1.7 | Requirements, design + threat model, task plan, ADRs 0001–0006 | DL3 | ✅ |
| 1.8 | Deterministic policy rules (gate, deadline) + tests | DL4 | ✅ |
| 1.9 | Ferrow policy pack (~30 policies) + DISP summary | DL4 | ✅ |
| 1.10 | Status update, week 1 | n/a | ✅ |

## Week 2

| # | Task | DL | Status |
|---|---|---|---|
| 2.1 | Schema, roles, RLS, bootstrap; Postgres 16 + pgvector 1.0 locally (Homebrew, pgvector built from source) | DL4 | ✅ |
| 2.2 | Synthetic customers/accounts/transactions per complaint with seeded answers (`datasets/synth.py`; 380 cases, 9,636 txns) | DL4 | ✅ |
| 2.3 | Policy ingestion: 118 section chunks, local embeddings ([ADR 0007](adr/0007-local-embeddings.md)) | DL4 | ✅ |
| 2.4 | `CaseState`; graph triage → investigate (SQL + policy search) → respond; SQL tool with RLS ([ADR 0008](adr/0008-customer-scoping-with-rls.md)) | DL4 | ✅ (tested with a fake model) |
| 2.5 | FastAPI `/resolve`, `/healthz` (API key); Dockerfile; Cloud Run deploy script | DL4 | ✅ (image not built yet: no Docker locally, Cloud Build on deploy) |
| 2.6 | Deploy to Cloud Run europe-west4, min 0, budget alert; first trace in Arize | DL4 | 🟡 first trace in Arize ✅; deploy waits on GCP project and hosted Postgres (D4) |
| 2.7 | ADR: hosted Postgres (Cloud SQL vs Neon) | DL4 | ⬜ decision needed |

## Week 3 (Gate 2)

| # | Task | DL | Status |
|---|---|---|---|
| 3.1 | Triage node (structured) + deadline via rules | DL4 | ✅ (live) |
| 3.2 | SQL tool with sqlglot validation + tests; policy search tool | DL4 | ✅ (pulled into Week 2) |
| 3.3 | MCP server (SDK 2.x) exposing both tools; agent calls the same functions in-process ([ADR 0009](adr/0009-tools-in-process-and-over-mcp.md)) | DL4 | ✅ |
| 3.4 | Decide node; gate node with `interrupt()` + Postgres checkpointer; ledger with independent €200 check; `/approve`, `/cases` | DL4 | ✅ |
| 3.5 | Respond node with citations + self-check | DL4 | ✅ citations checked; deterministic amount and tipping-off self-check with Haiku rewrite (W4) |
| 3.6 | Metrics, judges, `evals.run`, `evals.compare`, results JSON | DL5 | ✅ |
| 3.7 | Baseline run on golden CI split + holdout → `results/baseline.json`; [eval plan](eval-plan.md) | DL5 | ✅ CI 240, holdout 60, scenarios 40 ([baseline](eval-plan.md#baseline-gate-2-recorded-19-dec-2026)): **Gate 2** |
| 3.8 | [Data card](data-card.md), [API reference](api.md) + OpenAPI schema | DL5 | ✅ |
| 3.9 | 50 human grades (Tom, fictional; graded by the FDE) | DL6 | 🟡 graded by a model (Claude Opus 5.5, labelled as such), at the project owner's choice; human grades still open |

## Week 4 (Gate 3)

| # | Task | DL | Status |
|---|---|---|---|
| 4.1 | 40 scenarios incl. adversarial (injection, €200/€201, missing txn, PII, US law, scams) + runner | DL6 | ✅ baseline 25/40 |
| 4.2 | Judge calibration + agreement report | DL6 | 🟡 [done against model grades](eval-plan.md#judges-and-calibration): neither judge trusted yet; rubric v2 adopted |
| 4.3 | Failure analysis from traces → fixes → scenarios; failure-mode report | DL8 | ✅ [13 failure modes](failure-modes.md); scenarios 25 → 36/40 |
| 4.4 | `eval-gate.yml`: scenarios + golden subset on every PR; PR comment table | DL6 | ✅ runs on every PR; [first measured run](https://github.com/arushiguptacontact-sudo/ResolveLoop/actions/runs/50521979064) |
| 4.5 | Arize online evals on sampled traces | DL6 | ⬜ |
| 4.6 | Reviewer console (React + TS) | DL7 | ✅ served at `/console/` |
| 4.7 | Planted-regression PR blocked by CI; link in README | DL6 | ✅ [PR #1](https://github.com/arushiguptacontact-sudo/ResolveLoop/pull/1): unit tests + eval gate (violations 0 → 4). **Gate 3** |

## Week 5 (Gate 4)

| # | Task | DL | Status |
|---|---|---|---|
| 5.1 | Export triage traces (teacher labels) + CFPB train pool; leakage check | DL9 | ⬜ |
| 5.2 | LoRA fine-tune (Unsloth) on chosen small model | DL9 | ⬜ |
| 5.3 | vLLM service on Cloud Run L4, min 0 | DL9 | ⬜ |
| 5.4 | Swap triage via config; full eval through the same gate; A/B table | DL9 | ⬜ |
| 5.5 | Model card | DL9 | ⬜ |

## Week 6 (Gate 5)

| # | Task | DL | Status |
|---|---|---|---|
| 6.1 | Databricks port: MLflow tracing + `mlflow.genai.evaluate()`, UC function, Lakebase | DL11 | ✅ [port doc](ports/databricks.md): scenario parity on MLflow (37/40) and Lakebase (39/40), 0 violations; UC function parity 40/40 |
| 6.2 | AWS and NVIDIA one-page port notes | DL11 | ✅ [AWS](ports/aws.md) · [NVIDIA](ports/nvidia.md) |
| 6.3 | Runbook, closeout memo, client-journey "what changed" | DL10 | ✅ [runbook](runbook.md) · [closeout](closeout.md) · [client journey](client-journey.md#what-changed-for-the-client) |
| 6.4 | README results table, architecture diagram, 3-minute video | DL10 | 🟡 README and diagrams done; live URL up; video pending (project owner) |
| 6.5 | Pre-public scrub (narratives, secrets); make repo public | DL10 | 🟡 scrub passed (no secrets, narratives or personal data tracked); going public is the owner's call |
