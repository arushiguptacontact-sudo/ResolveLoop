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
| 2.1 | `db/schema.sql`, `roles.sql`; Postgres + pgvector running locally | DL4 | ⬜ (needs Docker) |
| 2.2 | Synthetic accounts/transactions per complaint with seeded answers (`data/synth/`) | DL4 | ⬜ |
| 2.3 | Policy ingestion: chunk + embed + load to pgvector (embedding ADR) | DL4 | ⬜ |
| 2.4 | `CaseState`; minimal graph triage → investigate (SQL) → respond | DL4 | ⬜ |
| 2.5 | FastAPI `/resolve`, `/healthz`; Dockerfile | DL4 | ⬜ |
| 2.6 | Deploy to Cloud Run europe-west4, min 0, budget alert; first trace in Arize | DL4 | ⬜ (needs GCP, Arize) |
| 2.7 | ADR: hosted Postgres (Cloud SQL vs Neon) | DL4 | ⬜ |

## Week 3 (Gate 2)

| # | Task | DL | Status |
|---|---|---|---|
| 3.1 | Triage node (structured) + deadline via rules | DL4 | ⬜ |
| 3.2 | SQL tool with sqlglot validation + tests; policy search tool | DL4 | ⬜ |
| 3.3 | MCP server exposing both tools; agent calls via MCP adapter | DL4 | ⬜ |
| 3.4 | Decide node; gate node with `interrupt()` + Postgres checkpointer; `/approve` | DL4 | ⬜ |
| 3.5 | Respond node with citations + self-check | DL4 | ⬜ |
| 3.6 | Metrics, judges, `run_eval.py`, results JSON | DL5 | ⬜ |
| 3.7 | Baseline run on golden CI split + holdout → `results/baseline.json`; eval plan | DL5 | ⬜ |
| 3.8 | Data card, API reference | DL5 | ⬜ |
| 3.9 | 50 human grades (Tom, fictional; graded by the FDE) | DL6 | ⬜ |

## Week 4 (Gate 3)

| # | Task | DL | Status |
|---|---|---|---|
| 4.1 | 40 scenarios incl. adversarial (injection, €200/€201, missing txn, PII, US law, scams) | DL6 | ⬜ |
| 4.2 | Judge calibration + agreement report | DL6 | ⬜ |
| 4.3 | Failure analysis from traces → fixes → scenarios; failure-mode report | DL8 | ⬜ |
| 4.4 | `eval-gate.yml`: scenarios + golden subset on every PR; PR comment table | DL6 | ⬜ |
| 4.5 | Arize online evals on sampled traces | DL6 | ⬜ |
| 4.6 | Reviewer console (React + TS) | DL7 | ⬜ |
| 4.7 | Planted-regression PR blocked by CI; link in README | DL6 | ⬜ |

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
| 6.1 | Databricks port: MLflow tracing + `mlflow.genai.evaluate()`, UC function, Lakebase | DL11 | ⬜ |
| 6.2 | AWS and NVIDIA one-page port notes | DL11 | ⬜ |
| 6.3 | Runbook, closeout memo, client-journey "what changed" | DL10 | ⬜ |
| 6.4 | README results table, architecture diagram, 3-minute video | DL10 | ⬜ |
| 6.5 | Pre-public scrub (narratives, secrets); make repo public | DL10 | ⬜ |
