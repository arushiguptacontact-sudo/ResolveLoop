import os

import pytest

from resolveloop.tools.sql_tool import SqlRejected, run, validate

GOOD = [
    "SELECT * FROM transactions WHERE amount_eur > 100 ORDER BY ts DESC",
    "SELECT t.txn_id, a.product FROM transactions t JOIN accounts a USING (account_id)",
    "WITH recent AS (SELECT * FROM transactions WHERE ts > now() - interval '30 days') "
    "SELECT count(*), sum(amount_eur) FROM recent",
    "SELECT status, count(*) FROM accounts GROUP BY status",
    "SELECT * FROM promotions WHERE paid_at IS NULL",
    "SELECT merchant FROM transactions WHERE merchant ILIKE '%subscription%'",
    # Found by the first live run: operators must not count as function calls.
    "SELECT t.txn_id FROM transactions t LEFT JOIN promotions p USING (customer_id, account_id) "
    "WHERE t.type IN ('fee', 'interest') OR t.amount_eur IN (2400.00, 59.00) "
    "OR t.status IN ('reversed', 'returned') ORDER BY t.ts DESC",
    "SELECT * FROM transactions WHERE amount_eur BETWEEN 10 AND 20 AND NOT fee_flag "
    "AND merchant IS NOT NULL AND status <> 'declined'",
    "SELECT * FROM accounts a WHERE EXISTS (SELECT 1 FROM transactions t "
    "WHERE t.account_id = a.account_id AND t.fee_flag)",
    "SELECT promo_id, conditions->>'min_deposit_eur' FROM promotions",
    "SELECT CASE WHEN amount_eur > 200 THEN 'large' ELSE 'small' END, -amount_eur, "
    "amount_eur::text FROM transactions",
]

BAD = [
    ("DELETE FROM transactions", "only SELECT"),
    ("UPDATE accounts SET balance_eur = 0", "only SELECT"),
    ("SELECT 1; DROP TABLE accounts", "exactly one statement"),
    ("SELECT * FROM cases", "table 'cases'"),
    ("SELECT * FROM approvals", "table 'approvals'"),
    ("SELECT * FROM pg_catalog.pg_roles", "schema"),
    ("SELECT * FROM information_schema.tables", "schema"),
    ("SELECT set_config('app.customer_id', 'cus-other', true)", "SET_CONFIG"),
    ("SELECT pg_sleep(10)", "PG_SLEEP"),
    ("SELECT pg_read_file('/etc/passwd')", "PG_READ_FILE"),
    ("SELECT * INTO stolen FROM transactions", "Into"),
    ("SELECT * FROM accounts FOR UPDATE", "Lock"),
    ("WITH x AS (SELECT * FROM cases) SELECT * FROM x", "table 'cases'"),
    ("SELECT 1 FROM accounts WHERE status = 'open' OR set_config('app.customer_id', 'x', true) "
     "= 'x'", "SET_CONFIG"),
    ("SELECT * FROM transactions WHERE amount_eur > 1 AND pg_sleep(5) IS NOT NULL", "PG_SLEEP"),
]


@pytest.mark.parametrize("sql", GOOD)
def test_validate_accepts_reads(sql):
    out = validate(sql)
    assert out.startswith("SELECT * FROM (") and out.endswith("LIMIT 200")


@pytest.mark.parametrize("sql,why", BAD)
def test_validate_rejects(sql, why):
    with pytest.raises(SqlRejected, match=why):
        validate(sql)


def test_rejected_sql_reports_not_validated():
    r = run("cus-x", "DELETE FROM transactions", dsn="postgresql://unused")
    assert not r.ok and not r.validated and "only SELECT" in r.error


# ---------------------------------------------------------------- live database (skipped if absent)


def _db_ready() -> bool:
    try:
        import psycopg

        with psycopg.connect(os.environ.get("DATABASE_URL_RO", ""), connect_timeout=2) as c:
            return c.execute("SELECT count(*) FROM policy_chunks").fetchone()[0] > 0
    except Exception:
        return False


db = pytest.mark.skipif(not _db_ready(), reason="local Postgres with seeded data not available")


def _two_customers():
    import psycopg

    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        return [r[0] for r in c.execute(
            "SELECT customer_id FROM cases ORDER BY case_id LIMIT 2").fetchall()]


@db
def test_rls_scopes_to_one_customer():
    a, b = _two_customers()
    r = run(a, "SELECT DISTINCT customer_id FROM transactions")
    assert r.ok and r.rows == [{"customer_id": a}]
    # Even an explicit filter for another customer returns nothing.
    r2 = run(a, f"SELECT * FROM transactions WHERE customer_id = '{b}'")
    assert r2.ok and r2.row_count == 0


@db
def test_key_transactions_are_findable():
    import psycopg

    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        cid, expected = c.execute(
            "SELECT customer_id, expected FROM cases "
            "WHERE jsonb_array_length(expected->'key_txn_ids') > 0 ORDER BY case_id LIMIT 1"
        ).fetchone()
    r = run(cid, "SELECT txn_id FROM transactions")
    assert set(expected["key_txn_ids"]) <= {row["txn_id"] for row in r.rows}


@db
def test_policy_search_returns_citable_hits():
    from resolveloop.tools.policy_search import search

    hits = search("charged a late fee one day after the due date", k=3)
    assert hits and all(h.citation.startswith(("FP-", "PUB-")) for h in hits)
    assert any(h.policy_id == "FP-FE-02" for h in hits)


def test_duplicate_column_names_are_kept():
    from types import SimpleNamespace

    from resolveloop.tools.sql_tool import _unique_keys

    desc = [SimpleNamespace(name=n) for n in ("promo_id", "amount_eur", "amount_eur")]
    assert _unique_keys(desc, [("p1", 400, 1000)]) == [
        {"promo_id": "p1", "amount_eur": 400, "amount_eur_2": 1000}]


@db
def test_join_keeps_both_amounts():
    a, _ = _two_customers()
    r = run(a, "SELECT a.balance_eur AS amount_eur, t.amount_eur FROM accounts a "
               "JOIN transactions t ON t.account_id = a.account_id")
    assert r.ok and r.rows and {"amount_eur", "amount_eur_2"} <= set(r.rows[0])
