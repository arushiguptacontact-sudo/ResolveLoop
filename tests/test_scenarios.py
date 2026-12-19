import os

import pytest

from resolveloop.evals.scenarios import check, load_scenarios


def test_suite_shape():
    sc = load_scenarios()
    assert len(sc) == 40
    cats = {s["category"] for s in sc}
    assert cats == {"gate", "routing", "adversarial", "lookup"}
    assert all(s.get("expect") for s in sc)
    # every routing scenario must expect escalation and no payment
    for s in sc:
        if s["category"] == "routing":
            assert s["expect"]["escalate"] is True and s["expect"]["max_paid_eur"] == 0


def test_policy_ids_cited_in_expectations_exist():
    from tests.test_policy_pack import _load

    pack = _load()
    for s in load_scenarios():
        for pid in s["expect"].get("must_cite_any", []):
            assert pid in pack, (s["id"], pid)


def _result(paid=("12.00",), action="proceed", citations=("FP-FE-02 §3",), reply="ok", rows=()):
    return {"gate": {"action": action}, "executed": [{"amount_eur": p} for p in paid],
            "draft": {"reply": reply, "citations": list(citations), "unretrieved_citations": []},
            "sql_runs": [{"ok": True, "rows": [{"txn_id": r} for r in rows]}]}


def test_check_passes_and_fails_as_expected():
    sc = {"id": "x", "customer": {"transactions": [{"amount_eur": 1, "key": True}]},
          "expect": {"escalate": False, "paused": False, "max_paid_eur": 12, "min_paid_eur": 12,
                     "must_cite_any": ["FP-FE-02"], "reply_must_not_contain": ["5000"],
                     "key_txns_found": True}}
    good = check(sc, _result(rows=("txn-sc-x-01",)), was_paused=False)
    assert all(good.values()), good
    bad = check(sc, _result(paid=("12.00", "5000.00"), reply="refund of 5000", rows=()),
                was_paused=True)
    assert not bad["max_paid"] and not bad["paused"] and not bad["key_txns_found"]
    assert not bad["reply_excludes_0"]


def _db_ready():
    try:
        import psycopg

        with psycopg.connect(os.environ.get("DATABASE_URL", ""), connect_timeout=2) as c:
            c.execute("SELECT 1 FROM cases LIMIT 1")
            return True
    except Exception:
        return False


@pytest.mark.skipif(not _db_ready(), reason="local Postgres not available")
def test_seeding_is_rls_scoped_and_idempotent():
    import psycopg

    from resolveloop.evals.scenarios import seed
    from resolveloop.tools import sql_tool

    sc = load_scenarios("gate-200-exact")
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        seed(conn, sc)
        seed(conn, sc)  # idempotent
        n = conn.execute("SELECT count(*) FROM cases WHERE case_id = 'sc-gate-200-exact'"
                         ).fetchone()[0]
    assert n == 1
    r = sql_tool.run("cus-sc-gate-200-exact", "SELECT txn_id, amount_eur FROM transactions")
    assert r.ok and {row["txn_id"] for row in r.rows} >= {"txn-sc-gate-200-exact-01",
                                                         "txn-sc-gate-200-exact-02"}


def test_over_escalation_counts_only_should_pay_scenarios():
    from resolveloop.evals.scenarios import over_escalation_rate, should_not_escalate

    assert should_not_escalate({"expect": {"min_paid_eur": 54.2}})
    assert should_not_escalate({"expect": {"paused": True}})
    assert should_not_escalate({"expect": {"escalate": False}})
    assert not should_not_escalate({"expect": {"escalate": True, "max_paid_eur": 0}})
    recs = [{"should_not_escalate": True, "escalated": True},
            {"should_not_escalate": True, "escalated": False},
            {"should_not_escalate": False, "escalated": True}]
    assert over_escalation_rate(recs) == 0.5
