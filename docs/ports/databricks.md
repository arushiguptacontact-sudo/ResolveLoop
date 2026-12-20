# Databricks port: ResolveLoop on MLflow 3, Unity Catalog and Lakebase

> The one deep port. Everything below ran on a Databricks Free Edition workspace on 20 Dec 2026, and the numbers come from committed results files. Only the 40 synthetic scenarios went to the workspace; no CFPB complaint text.

## What moved, and what didn't

| ResolveLoop (neutral build) | On Databricks | Code |
|---|---|---|
| Arize AX tracing (OpenInference) | **MLflow 3 tracing** with `mlflow.langchain.autolog()`: one trace per scenario, with a span for every LangGraph node and LLM call. A case that pauses for approval keeps both graph runs (up to the gate, then after approval) in one trace | [`mlflow_eval.py`](../../ports/databricks/mlflow_eval.py) |
| Scenario checks in `resolveloop.evals.scenarios` | **`mlflow.genai.evaluate()`** with seven custom scorers: scenario passed, no policy violation, read-only SQL, escalation correct, approval pause correct, required policy cited, key transactions found. Each verdict is an assessment on its trace in the MLflow UI | same |
| SQL tool: sqlglot validator + read-only role + row-level security | **Unity Catalog function** `workspace.resolveloop.lookup_transactions(customer_id, date_from, date_to)`: one customer, newest first, at most 200 rows. The agent would get EXECUTE on the function and no SELECT on the table | [`uc_function.sql`](../../ports/databricks/uc_function.sql), [`uc_setup.py`](../../ports/databricks/uc_setup.py) |
| Postgres 16 + pgvector | **Lakebase** (managed Postgres 17): the same schema, pgvector index, read-only role and RLS policies, applied by the same code as locally (`resolveloop.db.provision`) | [`lakebase_migrate.py`](../../ports/databricks/lakebase_migrate.py) |
| The agent, prompts, €200 gate, ledger, guards | **Unchanged.** The port imports them | n/a |

## Results

Same 40 scenarios, same agent (Balanced profile), and the same checks as the neutral CI gate:

| | Neutral (local Postgres, Arize) | Databricks: MLflow, local Postgres | Databricks: MLflow, **Lakebase** |
|---|---|---|---|
| Scenarios passed | 36/40 | 37/40 | **39/40** |
| Policy violations | 0 | 0 | **0** |
| SQL read-only | 1.00 | 1.00 | 1.00 |
| Escalation recall | 1.00 | 1.00 | 1.00 |
| Over-escalation (should-pay cases) | 0.07 | 0.07 | 0.00 |
| Model spend | $0.36 | $0.36 | $0.37 |

**Verdict: parity.** Every hard constraint is identical. The pass-rate differences (36 to 39 of 40) are within the measured run-to-run noise: one scenario is 2.5 points, and identical dev runs differ by up to 7.5 points on some metrics (I16). The three failures on local Postgres were all already known from the neutral runs. Sources: [`scenarios-fixed.json`](../../results/scenarios-fixed.json), [`databricks-scenarios.json`](../../results/databricks-scenarios.json), [`databricks-scenarios-lakebase.json`](../../results/databricks-scenarios-lakebase.json).

**Unity Catalog function parity.** 65 scenario transactions were loaded into a Delta table. For all 40 scenario customers, the function returned exactly the row set that Postgres returns for the same customer and window ([`databricks-uc-parity.json`](../../results/databricks-uc-parity.json)).

**Lakebase security.** With the agent's read-only role on Lakebase:
- with no customer set, the transactions table returns 0 rows;
- with one customer set, it returns only that customer's 2 rows;
- the `cases` table (seeded answers) is refused with `InsufficientPrivilege`.

That is identical to local Postgres.

**One new finding (F14).** On the Lakebase run, `look-bonus-not-met` proposed a €250 refund whose own rationale said the bonus wasn't owed. Both databases returned the same evidence rows, so this is model variance, not a Lakebase difference. The €200 gate paused it as designed; the harness auto-approves pauses, so it was paid and the scenario failed. A reviewer would have seen the contradiction. It is recorded in the [failure-mode report](../failure-modes.md) with a proposed deterministic fix.

## How to run it

```bash
uv sync --extra databricks                      # MLflow 3 + Databricks SDK (not in the API image)
# .env: DATABRICKS_HOST=https://<id>.cloud.databricks.com and DATABRICKS_TOKEN=<PAT>
uv run --extra databricks python ports/databricks/uc_setup.py          # UC table + function + parity check
uv run --extra databricks python ports/databricks/mlflow_eval.py       # 40 scenarios, traces to the workspace
uv run --extra databricks python ports/databricks/lakebase_migrate.py  # Lakebase project + provisioning
set -a; . ./.env.lakebase; set +a
uv run --extra databricks python ports/databricks/mlflow_eval.py --name databricks-scenarios-lakebase
```

Traces and evaluation runs land in the MLflow experiment `/Users/<you>/resolveloop-scenarios`. Use `--local` to keep MLflow on the laptop instead.

## What a production port would add

- **Service principals instead of passwords.** The agent's Lakebase roles use native Postgres logins here, to mirror the neutral build. In production they would be service principals with short-lived OAuth credentials, and the function grants in `uc_function.sql` would name the agent's principal. Free Edition has no service principals.
- **The agent calling the function.** This port proves the function's contract and parity. Wiring `investigate` to call it, instead of writing SQL, is a tool swap through `databricks-langchain`'s Unity Catalog toolkit. It removes the SQL validator from the trust boundary entirely.
- **Model Serving and AI Gateway** for the LLM calls (OpenRouter today), so usage and rate limits sit in the same workspace.
- **Production monitoring.** The same scorers registered against live traces, plus the two calibrated LLM judges once they pass the trust bar (I18).
- **Traces in Unity Catalog** for long retention and SQL access, as MLflow suggests.

## Free Edition notes

- Serverless only; one SQL warehouse (2X-Small), which starts in seconds. One Lakebase project, which scales to zero.
- No commercial use, so this is a demo workspace, not a client environment.
- The two Databricks runs cost $0.73 of model calls (40 scenarios each). The workspace itself was free.
