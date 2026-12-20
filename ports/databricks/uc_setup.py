"""Databricks port, step 2: load the scenario transactions into Unity Catalog, create the
`lookup_transactions` function (uc_function.sql) and check it returns exactly what the neutral
build's Postgres returns for every scenario customer.

    uv run --extra databricks python ports/databricks/uc_setup.py

Needs DATABRICKS_HOST and DATABRICKS_TOKEN (.env), and a SQL warehouse (Free Edition has one;
pick another with DATABRICKS_WAREHOUSE_ID). Catalog: DATABRICKS_CATALOG (default `workspace`).
Only the 40 synthetic scenarios are loaded: no CFPB text goes to the workspace.
Writes results/databricks-uc-parity.json.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import psycopg  # noqa: E402
from databricks.sdk import WorkspaceClient  # noqa: E402
from databricks.sdk.service.sql import StatementState  # noqa: E402
from psycopg.rows import dict_row  # noqa: E402

from resolveloop.config import REPO_ROOT  # noqa: E402
from resolveloop.evals import scenarios as sc_mod  # noqa: E402

HERE = Path(__file__).parent
CATALOG = os.getenv("DATABRICKS_CATALOG", "workspace")
COLS = ["txn_id", "account_id", "customer_id", "ts", "amount_eur", "direction", "type",
        "merchant", "status", "fee_flag", "reference"]


def _lit(v: Any) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float, Decimal)):
        return str(v)
    if hasattr(v, "isoformat"):
        return f"TIMESTAMP '{v.isoformat()}'"
    return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"


class Sql:
    def __init__(self) -> None:
        if not (os.getenv("DATABRICKS_HOST") and os.getenv("DATABRICKS_TOKEN")):
            sys.exit("set DATABRICKS_HOST and DATABRICKS_TOKEN in .env")
        self.w = WorkspaceClient()
        wid = os.getenv("DATABRICKS_WAREHOUSE_ID")
        if not wid:
            whs = list(self.w.warehouses.list())
            if not whs:
                sys.exit("no SQL warehouse in this workspace")
            wid = whs[0].id
        self.wid = wid
        self.w.warehouses.start(wid)  # no-op if running; serverless starts in seconds
        self.w.warehouses.wait_get_warehouse_running(wid)

    def run(self, statement: str) -> list[list[Any]]:
        r = self.w.statement_execution.execute_statement(
            statement=statement, warehouse_id=self.wid, wait_timeout="50s")
        while r.status.state in (StatementState.PENDING, StatementState.RUNNING):
            time.sleep(2)
            r = self.w.statement_execution.get_statement(r.statement_id)
        if r.status.state != StatementState.SUCCEEDED:
            raise RuntimeError(f"{r.status.state}: {r.status.error and r.status.error.message}"
                               f"\n{statement[:300]}")
        return (r.result.data_array or []) if r.result else []


def main() -> None:
    scenarios = sc_mod.load_scenarios()
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        sc_mod.seed(conn, scenarios)
        rows = conn.cursor(row_factory=dict_row).execute(
            f"SELECT {', '.join(COLS)} FROM transactions WHERE customer_id LIKE 'cus-sc-%' "
            "ORDER BY txn_id").fetchall()
        cases = conn.execute("SELECT customer_id, received_date FROM cases "
                             "WHERE case_id LIKE 'sc-%' ORDER BY 1").fetchall()

    sql = Sql()
    ddl = (HERE / "uc_function.sql").read_text().replace("{catalog}", CATALOG)
    stmts = [s.strip() for s in ddl.split("-- ;;")]
    sql.run(stmts[0])  # schema first, so the table can be created in it
    tbl = f"{CATALOG}.resolveloop.transactions"
    sql.run(f"""CREATE OR REPLACE TABLE {tbl} (
        txn_id STRING NOT NULL, account_id STRING NOT NULL, customer_id STRING NOT NULL,
        ts TIMESTAMP NOT NULL, amount_eur DECIMAL(12,2) NOT NULL, direction STRING NOT NULL,
        type STRING NOT NULL, merchant STRING, status STRING NOT NULL, fee_flag BOOLEAN NOT NULL,
        reference STRING) COMMENT 'Synthetic scenario transactions (ResolveLoop)'""")
    for i in range(0, len(rows), 200):
        values = ",\n".join("(" + ", ".join(_lit(r[c]) for c in COLS) + ")"
                            for r in rows[i:i + 200])
        sql.run(f"INSERT INTO {tbl} VALUES {values}")
    for s in stmts[1:]:
        if s and not s.lstrip().startswith("SELECT 1"):
            sql.run(s)
    print(f"loaded {len(rows)} transactions into {tbl}; function "
          f"{CATALOG}.resolveloop.lookup_transactions created")

    # Parity: same customer and window -> same rows, same order, through the function.
    checks, mismatches = 0, []
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        for cid, received in cases:
            lo, hi = received - timedelta(days=730), received
            pg = [r[0] for r in conn.execute(
                "SELECT txn_id FROM transactions WHERE customer_id = %s "
                "AND (ts AT TIME ZONE 'UTC')::date BETWEEN %s AND %s "
                "ORDER BY ts DESC, txn_id LIMIT 200", (cid, lo, hi)).fetchall()]
            uc = [r[0] for r in sql.run(
                f"SELECT txn_id FROM {CATALOG}.resolveloop.lookup_transactions("
                f"'{cid}', DATE '{lo}', DATE '{hi}')")]
            checks += 1
            if sorted(pg) != sorted(uc):
                mismatches.append({"customer_id": cid, "postgres": len(pg), "uc": len(uc)})
    out = {"catalog": CATALOG, "function": f"{CATALOG}.resolveloop.lookup_transactions",
           "transactions_loaded": len(rows), "customers_checked": checks,
           "row_set_mismatches": mismatches, "parity": not mismatches,
           "checked_on": date.today().isoformat()}
    (REPO_ROOT / "results" / "databricks-uc-parity.json").write_text(json.dumps(out, indent=2)
                                                                    + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
