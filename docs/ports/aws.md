# Port note: ResolveLoop on AWS (Bedrock AgentCore)

> One page, not built. It maps what ResolveLoop already does onto AgentCore, so the work on day one of an AWS engagement is known. Product facts were checked against the AgentCore developer guide in December 2026 (links below).

## Mapping

| ResolveLoop today | On AWS | What changes |
|---|---|---|
| FastAPI + LangGraph container on Cloud Run | **AgentCore Runtime**: the same image, plus a thin adapter for the runtime's HTTP contract (`POST /invocations`, `GET /ping` returning `{"status": "Healthy"}`, port 8080) | Add two routes that call the existing `run_case` and health check. Build for **ARM64** (the runtime default) or choose x86_64 on platform version V2. LangGraph is a supported framework |
| Tools in-process and over MCP (`lookup_transactions`, `search_policy`) | **AgentCore Gateway**: the MCP server, or the two functions as Lambda targets, behind one gateway | The agent calls tools through the gateway, so a policy engine can see every call |
| The €200 rule, enforced twice in code (the gate pauses for approval; the ledger refuses unapproved payments) | **AgentCore Policy** in ENFORCE mode on the gateway, as a **third, independent layer** that refuses the payment tool call itself | See the policy below. The code checks stay: Policy refuses, but cannot pause and ask a person |
| Postgres 16 + pgvector, read-only role, row-level security | Aurora PostgreSQL (pgvector supported); same schema, roles and RLS via `resolveloop.db.provision` | Connection strings in Secrets Manager |
| OpenRouter (Claude Haiku 5.5 / Sonnet 5.5), per-node routing in `config/models.yaml` | **Amazon Bedrock** with the same Claude models | A provider entry in the config; the nodes don't change |
| Arize AX tracing (OpenInference) | **AgentCore Observability** (OpenTelemetry): LangGraph spans arrive as they do today | Change the exporter endpoint; the instrumentation stays |
| Eval harness + CI gate; judges calibrated against grades | **AgentCore Evaluations**: custom LLM-as-judge evaluators with our two rubrics, and custom code evaluators for the deterministic checks; online evaluation on sampled production traces | The CI gate stays in GitHub Actions, the source of truth for "does this change ship"; AgentCore Evaluations watches production |

## The €200 rule as an AgentCore policy (Cedar)

Policies default to deny, a `forbid` always overrides a `permit`, and tool arguments are read as `context.input.<name>`. Assuming the gateway target is `Ledger` with a tool `execute_remedy(customer_id, kind, amount_eur, approval_id)`:

```cedar
// Refunds and fee reversals of up to €200 may be executed by the agent.
permit(principal,
  action == AgentCore::Action::"Ledger___execute_remedy",
  resource == AgentCore::Gateway::"<gateway-arn>")
when { context.input.amount_eur <= decimal("200.00") };

// Above €200, only with an approval issued by the reviewer console.
permit(principal,
  action == AgentCore::Action::"Ledger___execute_remedy",
  resource == AgentCore::Gateway::"<gateway-arn>")
when { context.input.amount_eur > decimal("200.00") && context.input has approval_id };
```

`approval_id` must be checked by the ledger tool against the approvals table, because Policy cannot see the database. Policy guarantees that no call over €200 *without* one ever reaches the tool. A planted change like PR #1 (raising the threshold in code to €2,000) would still be refused at the gateway. That is the same "measure the rule independently of the code" lesson as F13.

## What would be verified first

1. Whether `decimal` comparisons work on a JSON `number` argument as written. The schema maps `number` to Cedar `Decimal`; otherwise pass amounts in cents as an `integer`.
2. That the existing 40 scenarios pass with the gateway in the path. The gate scenarios at €200.00, €200.01 and €201 are the policy's acceptance test.
3. Online evaluation's sampling options and cost, before switching it on.

Sources: [policy getting started](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-getting-started.html) · [policy authoring guide](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/policy-authoring-guide.html) · [runtime HTTP contract](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-http-protocol-contract.html) · [Evaluations](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/evaluations.html) · [custom evaluators](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/custom-evaluators.html)
