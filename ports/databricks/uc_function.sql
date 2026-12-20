-- Databricks port, step 2: the transaction lookup as a governed Unity Catalog function.
-- Applied by ports/databricks/uc_setup.py ({catalog} is substituted; Free Edition: `workspace`).
--
-- In the neutral build the agent writes SQL, and three layers keep it safe: a sqlglot validator
-- (one SELECT, allow-listed tables, LIMIT), a read-only Postgres role, and row-level security
-- scoped to the case's customer. On Databricks the same contract becomes a function: the agent
-- gets EXECUTE on the function and no SELECT on the table, so it can only ever read one
-- customer's rows, newest first, at most 200. uc_setup.py splits statements on separator lines.

CREATE SCHEMA IF NOT EXISTS {catalog}.resolveloop
COMMENT 'ResolveLoop (fictional Ferrow Bank): synthetic scenario data only'
-- ;;
CREATE OR REPLACE FUNCTION {catalog}.resolveloop.lookup_transactions(
  p_customer_id STRING COMMENT 'Ferrow customer id; only this customer''s rows are returned',
  p_date_from   DATE   COMMENT 'first day to include',
  p_date_to     DATE   COMMENT 'last day to include'
)
RETURNS TABLE (
  txn_id STRING, account_id STRING, ts TIMESTAMP, amount_eur DECIMAL(12,2), direction STRING,
  type STRING, merchant STRING, status STRING, fee_flag BOOLEAN, reference STRING
)
COMMENT 'Read-only transaction lookup for the ResolveLoop complaints agent: one customer, a date window, newest first, at most 200 rows. Same contract as the neutral build''s SQL tool (sqlglot + read-only role + RLS).'
RETURN
  SELECT t.txn_id, t.account_id, t.ts, t.amount_eur, t.direction, t.type, t.merchant, t.status,
         t.fee_flag, t.reference
  FROM {catalog}.resolveloop.transactions AS t
  WHERE t.customer_id = p_customer_id
    AND to_date(t.ts) BETWEEN p_date_from AND p_date_to
  ORDER BY t.ts DESC
  LIMIT 200
-- ;;
-- With a service principal for the agent (not available on Free Edition), the grants would be:
--   GRANT USE CATALOG ON CATALOG {catalog} TO `resolveloop-agent`;
--   GRANT USE SCHEMA ON SCHEMA {catalog}.resolveloop TO `resolveloop-agent`;
--   GRANT EXECUTE ON FUNCTION {catalog}.resolveloop.lookup_transactions TO `resolveloop-agent`;
-- and deliberately no SELECT on {catalog}.resolveloop.transactions.
SELECT 1
