# 00 · Account research brief (pre-engagement)

> Audience: the FDE and the vendor account team, before the Ferrow Bank kickoff. Counts are **real**, pulled by the signal miner on 17 Dec 2026 from public job feeds. Regenerate with `make mine`. Full table: [docs/evidence/evidence_table.md](../../evidence/evidence_table.md).

## Why this matters for the engagement

Each of the three platforms now sells the same loop: **production traces → evals → a better, cheaper agent**. Their FDEs are hired to run that loop inside a customer's environment. Ferrow Bank's problem (free-text complaints, account lookups, policy, a hard refund control, cost at volume) exercises every step of it. So the engagement is built once on open tools and then ported to the platform the customer buys.

## What the listings ask for (17 Dec 2026)

| Company | FDE listings | In UK / DE / NL / IE | Keyword share: evals / agents / RAG / fine-tuning | Feed |
|---|---|---|---|---|
| Databricks | 71 of 779 open jobs | 16: London 10, Amsterdam 3, Munich 2, Berlin 1 | 69% / 20% / 17% / 15% | Greenhouse |
| AWS | 86 (FDE-titled, amazon.jobs search) | 19: London 13, Berlin 6 | 87% / 95% / 38% / 6% | amazon.jobs |
| NVIDIA | FDE roles are US-only; EU work sits under Solutions Architect titles | Manual capture pending | n/a | Workday (429: manual) |
| Palantir (baseline) | 65 of 309 open jobs | 9: London 8, Munich 1 | 3% / 5% / 0% / 0% | Lever |

**How to read it:** keyword shares are deterministic regex tags on listing text after stripping company boilerplate. Without that step, Databricks' "About us" paragraph made 100% of its listings look agentic. LLM-extracted skills fill in once an OpenRouter key is set. Palantir is the control: the original FDE role, where evals barely appear (3%). For the AI-platform vendors, evaluation is now the headline requirement (69% Databricks, 87% AWS).

## What each vendor ships for the loop

| Vendor | Loop product | What it means for Ferrow | Recent signal (RSS, Dec 2026) |
|---|---|---|---|
| Databricks | coSTAR on MLflow: harness, traces, agentic judges aligned to human grades, CI | Port target 1: rerun the scenario suite with `mlflow.genai.evaluate()`, SQL tool as a Unity Catalog function, tables in Lakebase | "Building self-improving agents with Issue Detection powered by MLflow" (15 Dec) |
| AWS | AgentCore Evaluations, Policy (Cedar), Optimization | The €200 refund rule is exactly the AgentCore Policy demo case | "Bedrock Guardrails in AgentCore Policy authoring", "Human-in-the-loop multi-agent workflows with AgentCore" (15 Dec) |
| NVIDIA | Data Flywheel Blueprint (NeMo), NeMo Agent Toolkit, NeMo Guardrails | The distilled triage model is the flywheel pattern on Ferrow's own traffic | "Nemotron 3.5 Decision brings fast, accurate decisions to AI agents" (15 Dec) |

## Positioning for the account team

- **Lead with Databricks:** FDE roles are open in London, Amsterdam, Munich and Berlin, and a fintech complaints workload fits Text2SQL plus RAG on Lakebase.
- **AWS story:** policy enforced outside the model, plus online evaluation.
- **NVIDIA story (EU Solutions Architect roles):** small-model distillation and guardrails, governance under the EU AI Act.
