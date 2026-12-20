# API reference

> For integrators. The machine-readable schema is [api/openapi.json](api/openapi.json), generated from the FastAPI app. Interactive docs are served at `/docs` when the API runs (`make serve`).

Every endpoint except `/health` and `/` needs the header `X-API-Key: <your personal key>`. The key decides your role ([ADR 0012](adr/0012-rbac.md)):

| | `GET /me`, `GET /cases*`, `GET /customers` | `POST /resolve` | `POST /approve/{id}` |
|---|---|---|---|
| handler | ✅ | ✅ | 403 |
| approver | ✅ | ✅ | ✅, but 403 on a case they filed (four-eyes) |
| auditor | ✅ | 403 | 403 |
| operator (break-glass key) | ✅ | ✅ | 403 |

A missing or unknown key gets **401**; a role without the permission gets **403**. `GET /me` returns `{user_id, name, role, permissions}`. `POST /approve` takes only `decision` and `note`: the approver recorded is the key's owner.

## `POST /resolve`

Runs one complaint through triage → investigate → decide → gate → respond.

The request takes **either** a seeded case:

```json
{"case_id": "case-21470286"}
```

**or** a new complaint for an existing (synthetic) customer:

```json
{"customer_id": "cus-1a2b3c4d5e", "narrative": "I was charged a €12 late fee...", "received_date": "2026-12-18"}
```

The narrative is scrubbed (emails, phone numbers, URLs, long numbers) before any model sees it.

The response `status` is either `completed` or `needs_approval`:

```json
{
  "status": "needs_approval",
  "case_id": "case-21470286",
  "thread_id": "case-21470286:9f3a1c2e",
  "triage": {"product": "current_account", "issue": "account_opening_closing", "flags": [],
             "urgency": "normal", "summary": "..."},
  "deadline": {"type": "8_weeks", "due_date": "2027-02-12"},
  "evidence": {"sql": "SELECT ...", "sql_ok": true, "rows": [...],
               "policies": ["FP-AC-04 §2", "FP-AC-04 §3", "..."]},
  "remedies": [{"kind": "refund", "amount_eur": 1000.0, "reason": "FP-AC-04 §2 ..."}],
  "gate": {"action": "needs_approval", "total_eur": "1000.00", "reasons": ["total €1000.00 exceeds €200.00"]},
  "executed": [],
  "draft": null,
  "approval_request": {"case_id": "...", "thread_id": "...", "total_eur": "1000.00", "remedies": [...], "rationale": "..."},
  "metrics": {"cost_usd": 0.0123, "input_tokens": 9876, "output_tokens": 1234, "seconds": 8.4}
}
```

When `status` is `completed`, `draft` holds `{outcome, reply, citations, unretrieved_citations}`. `gate.action` is one of `proceed`, `approved`, `denied` or `escalate`. Nothing is paid while a case is `needs_approval`.

## `GET /cases?status=pending`

The approval queue, oldest first. Each item has `thread_id`, `case_id`, `total_eur`, `remedies`, `requested_at`, `customer_id` and `received_date`.

## `GET /cases?status=all`

The case log, newest first: one row per agent run, written when it completes or pauses and updated when a reviewer decides. `status` filters by `completed`, `escalated`, `needs_approval`, `approved` or `denied`. Each row has `thread_id`, `case_id`, `customer_id`, `source` (`seeded` or `new`), `received_date`, `status`, `outcome`, `product`, `issue`, `flags`, `deadline_type`, `due_date`, `total_eur` (proposed), `paid_eur`, `cost_usd`, `seconds`, `created_at`, `updated_at`, and the decision (`approver`, `decision_note`, `decided_at`) where there was one. The full run is at `GET /cases/{thread_id}`, which now also returns `customer_id`, `gate`, `executed` and the `draft` reply.

## `GET /customers`

Customers a handler can file a new complaint for (scenario customers first), each with `products` and one `example_complaint`. On the live demo they are the 40 synthetic scenario customers. A new complaint is `POST /resolve` with `customer_id`, `narrative` and `received_date`. Its case ID starts with `adhoc-`.

## `POST /approve/{thread_id}`

Approves or denies a paused case, which then resumes and completes:

```json
{"decision": "approved", "note": "Bonus conditions met per FP-AC-04 §2"}
```

The response is the same shape as `/resolve`, with `status: completed`. It returns `409` if the case has no pending approval, for example because it was already decided.

## `GET /health`

Also served as `/healthz`. On Cloud Run use `/health`, because the `run.app` domain intercepts `/healthz` and returns its own 404.

`{"status": "ok", "db": "ok"}`, or `degraded` if the database is unreachable. No API key needed.

## MCP tools

The same investigation tools are available over MCP (`uv run python -m resolveloop.mcp_server`):
- `lookup_transactions(customer_id, sql)`
- `search_policy(query, k)`

Both are annotated read-only. See [ADR 0009](adr/0009-tools-in-process-and-over-mcp.md).
