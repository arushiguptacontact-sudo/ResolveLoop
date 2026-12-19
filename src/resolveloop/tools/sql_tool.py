"""Read-only, customer-scoped SQL lookups for the investigate step.

Defence in depth: the model's SQL must pass every layer.
  1. sqlglot parse: exactly one statement, a SELECT (CTEs and UNIONs allowed);
     no DML/DDL, no SELECT INTO, no row locks.
  2. Allow-listed tables only (customers, accounts, transactions, promotions);
     no system catalogs, and never `cases` (the seeded answers).
  3. Allow-listed functions only, so set_config(), pg_sleep(), file and
     large-object functions can't be called.
  4. Wrapped in a LIMIT, executed as the read-only role (read-only
     transaction, 5 s statement timeout) with row-level security pinned to one
     customer via `app.customer_id`.
"""

from __future__ import annotations

import os
from datetime import date, datetime
from decimal import Decimal
from typing import Any

import psycopg
import sqlglot
from psycopg.rows import tuple_row
from pydantic import BaseModel
from sqlglot import exp

from resolveloop.config import REPO_ROOT  # noqa: F401  (loads .env)

ALLOWED_TABLES = {"customers", "accounts", "transactions", "promotions"}
ALLOWED_FUNCTIONS = {
    "COUNT", "SUM", "AVG", "MIN", "MAX", "ABS", "ROUND", "COALESCE", "NULLIF", "GREATEST",
    "LEAST", "LOWER", "UPPER", "LENGTH", "TRIM", "SUBSTRING", "CONCAT", "DATE_TRUNC",
    "TIMESTAMP_TRUNC", "EXTRACT", "CURRENT_DATE", "CURRENT_TIMESTAMP", "NOW", "CAST", "TRY_CAST",
    "TO_CHAR", "DATE", "CASE", "IF", "STRING_AGG", "ARRAY_AGG", "GROUP_CONCAT", "EXISTS",
}
FORBIDDEN_NODES = (exp.Insert, exp.Update, exp.Delete, exp.Create, exp.Drop, exp.Alter,
                   exp.Command, exp.Into, exp.Lock, exp.Merge, exp.TruncateTable, exp.Copy)
ROW_LIMIT = 200


class SqlRejected(ValueError):
    """The statement failed validation; the message is safe to show the model."""


class SqlResult(BaseModel):
    ok: bool
    sql: str
    rows: list[dict[str, Any]] = []
    row_count: int = 0
    error: str | None = None
    validated: bool = False  # passed the read-only checks (feeds the SQL read-only metric)


def _func_name(node: exp.Func) -> str:
    if isinstance(node, exp.Anonymous):
        return str(node.name).upper()
    return node.sql_name().upper()


def validate(sql: str) -> str:
    """Return the SQL to execute (wrapped with a LIMIT) or raise SqlRejected."""
    try:
        statements = [s for s in sqlglot.parse(sql, read="postgres") if s is not None]
    except sqlglot.errors.ParseError as e:
        raise SqlRejected(f"could not parse SQL: {e}") from e
    if len(statements) != 1:
        raise SqlRejected("exactly one statement is allowed")
    tree = statements[0]
    if not isinstance(tree, exp.Query):
        raise SqlRejected("only SELECT queries are allowed")
    for node in tree.walk():
        if isinstance(node, FORBIDDEN_NODES):
            raise SqlRejected(f"{type(node).__name__} is not allowed")

    cte_names = {c.alias_or_name.lower() for c in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        name = table.name.lower()
        if name in cte_names:
            continue
        if table.db and table.db.lower() != "public":
            raise SqlRejected(f"schema '{table.db}' is not allowed")
        if name not in ALLOWED_TABLES:
            raise SqlRejected(f"table '{name}' is not allowed; use {sorted(ALLOWED_TABLES)}")

    for fn in tree.find_all(exp.Func):
        # sqlglot models AND/OR and binary operators (e.g. JSON ->>) as Func subclasses;
        # they are operators, not function calls. Real calls are still allow-listed.
        if isinstance(fn, exp.Connector | exp.Binary):
            continue
        name = _func_name(fn)
        if name not in ALLOWED_FUNCTIONS:
            raise SqlRejected(f"function {name}() is not allowed")

    inner = tree.sql(dialect="postgres")
    return f"SELECT * FROM ({inner}) AS q LIMIT {ROW_LIMIT}"


def _jsonable(v: Any) -> Any:
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, datetime | date):
        return v.isoformat()
    return v


def run(customer_id: str, sql: str, dsn: str | None = None) -> SqlResult:
    try:
        safe = validate(sql)
    except SqlRejected as e:
        return SqlResult(ok=False, sql=sql, error=str(e), validated=False)
    dsn = dsn or os.environ["DATABASE_URL_RO"]
    try:
        with psycopg.connect(dsn, row_factory=tuple_row) as conn, conn.transaction():
            conn.execute("SELECT set_config('app.customer_id', %s, true)", (customer_id,))
            cur = conn.execute(safe)
            rows = _unique_keys(cur.description, cur.fetchall())
    except psycopg.Error as e:
        return SqlResult(ok=False, sql=sql, error=f"database error: {e.diag.message_primary or e}",
                         validated=True)
    clean = [{k: _jsonable(v) for k, v in r.items()} for r in rows]
    return SqlResult(ok=True, sql=sql, rows=clean, row_count=len(clean), validated=True)


def _unique_keys(description, rows: list[tuple]) -> list[dict[str, Any]]:
    """Rows as dicts without losing columns that share a name. A dict row factory keeps only
    the last of two "amount_eur" columns in a join, which hid a bonus amount behind a deposit
    amount in Week 4; repeats become amount_eur_2, amount_eur_3, ..."""
    names, seen = [], {}
    for col in description or []:
        n = col.name
        seen[n] = seen.get(n, 0) + 1
        names.append(n if seen[n] == 1 else f"{n}_{seen[n]}")
    return [dict(zip(names, r, strict=True)) for r in rows]


SCHEMA_HINT = """Tables (PostgreSQL; you only ever see the complaining customer's rows):
customers(customer_id, name_token, country, vulnerable_flag, created_at)
accounts(account_id, customer_id, product, status['open'|'restricted'|'closed'], opened_at,
         closed_at, balance_eur)
transactions(txn_id, account_id, customer_id, ts, amount_eur >= 0, direction['debit'|'credit'],
             type['card_payment'|'transfer_out'|'transfer_in'|'fee'|'interest'|'direct_debit'|
                  'loan_repayment'|'card_repayment'], merchant, status['posted'|'pending'|
             'declined'|'returned'|'reversed'], fee_flag, reference)
promotions(promo_id, customer_id, account_id, name, conditions jsonb, conditions_met_at, paid_at,
           amount_eur)"""
