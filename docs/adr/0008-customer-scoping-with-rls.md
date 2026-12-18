# ADR 0008 · Customer scoping with Postgres row-level security

**Status:** accepted (Week 2) · **Deciders:** FDE, Jonas Becker (fictional)

## Context
The design required every lookup to be "scoped to the complaining customer". Rewriting arbitrary model-written SQL to inject a `customer_id` filter is fragile (subqueries, CTEs, UNIONs, joins).

## Decision
Enforce scoping **in the database**. Row-level security policies on `customers`, `accounts`, `transactions` and `promotions` let the read-only role see only rows where `customer_id = current_setting('app.customer_id')`. The SQL tool sets it with `set_config(..., is_local => true)` inside the transaction, before running the model's query.

The query layer still validates every statement (sqlglot): one SELECT, allow-listed tables, and **allow-listed functions**. The function allow-list is what stops the model calling `set_config()` itself to switch customers. The read-only role also has `default_transaction_read_only = on` and a 5 s `statement_timeout`, and has no grant on `cases` (the seeded answers) or `approvals`.

## Verified
- As the read-only role with no customer set: 0 rows. With one customer set: only that customer's rows.
- `WHERE customer_id = '<another customer>'` returns nothing.
- `cases` and `approvals`: permission denied. `DELETE`: rejected in a read-only transaction.
- Tests: `tests/test_sql_tool.py` (13 rejection cases + live RLS tests).

## Consequences
Maps directly to Unity Catalog row filters (Databricks port) and Aurora PostgreSQL RLS (AWS).
