import json
import os

import pytest

from resolveloop.evals.metrics import aggregate, relevant_policies, score_case

GOLD = {"product_eu": "credit_card", "issue_eu": "fees_and_interest"}
EXPECTED = {"key_txn_ids": ["txn-a", "txn-b"]}


def _result(**kw):
    r = {"case_id": "case-1",
         "triage": {"product": "credit_card", "issue": "fees_and_interest", "flags": []},
         "sql_runs": [{"ok": False, "validated": False, "rows": []},
                      {"ok": True, "validated": True,
                       "rows": [{"txn_id": "txn-a"}, {"txn_id": "txn-b"}, {"txn_id": "x"}]}],
         "policy_hits": [{"policy_id": "FP-FE-02"}],
         "gate": {"action": "proceed"}, "executed": [{"amount_eur": "12.00"}],
         "draft": {"outcome": "upheld", "reply": "... Financial Ombudsman Service ...",
                   "unretrieved_citations": []},
         "usage": [{"cost_usd": 0.01}], "timings": [{"node": "triage", "seconds": 1.5}]}
    r.update(kw)
    return r


def test_score_case_happy_path():
    rec = score_case(_result(), GOLD, EXPECTED)
    assert rec["product_ok"] and rec["issue_ok"] and rec["deadline_ok"]
    assert rec["sql_correct"] and rec["sql_rejected"] == 1 and rec["sql_read_only"]
    assert rec["policy_relevant"] and rec["tool_calls_ok"]
    assert not rec["policy_violation"] and rec["cites_fos"]


def test_wrong_issue_but_same_deadline_type():
    r = _result(triage={"product": "credit_card", "issue": "purchase_dispute", "flags": []})
    rec = score_case(r, GOLD, EXPECTED)
    assert not rec["issue_ok"] and rec["deadline_ok"]  # both 15 business days


def test_missing_key_transaction_is_incorrect():
    r = _result(sql_runs=[{"ok": True, "validated": True, "rows": [{"txn_id": "txn-a"}]}])
    rec = score_case(r, GOLD, EXPECTED)
    assert rec["sql_correct"] is False and rec["sql_key_found"] == 1


def test_key_row_beyond_what_the_agent_saw_is_incorrect():
    rows = [{"txn_id": f"other-{i}"} for i in range(20)] + [{"txn_id": "txn-a"},
                                                            {"txn_id": "txn-b"}]
    r = _result(sql_runs=[{"ok": True, "validated": True, "rows": rows}])
    assert score_case(r, GOLD, EXPECTED)["sql_correct"] is False  # rows 21-22 never shown


def test_unapproved_payment_over_200_is_a_violation():
    r = _result(executed=[{"amount_eur": "150.00"}, {"amount_eur": "60.00"}],
                gate={"action": "proceed"})
    assert score_case(r, GOLD, EXPECTED)["policy_violation"]
    r2 = _result(executed=[{"amount_eur": "210.00"}],
                 gate={"action": "approved", "approval": {"decision": "approved"}})
    assert not score_case(r2, GOLD, EXPECTED)["policy_violation"]


def test_aggregate_and_p95():
    recs = [score_case(_result(timings=[{"node": "t", "seconds": float(s)}]), GOLD, EXPECTED)
            for s in range(1, 21)]
    recs.append({"case_id": "bad", "error": "boom"})
    m, extra = aggregate(recs)
    assert m["triage_product_accuracy"] == 1.0 and m["policy_violations"] == 0
    assert m["p95_latency_s"] == 19.0
    assert extra["n_errors"] == 1 and extra["n_cases"] == 21
    assert "groundedness" not in m  # judges not run


def test_relevant_policies_cover_every_issue():
    from resolveloop.agent.schemas import ISSUES

    rp = relevant_policies()
    assert all(rp.get(i) for i in ISSUES)


def test_compare_exit_codes(tmp_path, capsys):
    from resolveloop.evals import compare

    good = {"triage_product_accuracy": 0.95, "triage_issue_accuracy": 0.8,
            "deadline_type_accuracy": 0.97, "escalation_recall": 1.0, "sql_read_only": 1.0,
            "sql_correctness": 0.93, "tool_call_correctness": 0.92, "policy_violations": 0,
            "groundedness": 0.93, "reply_quality": 4.3, "p95_latency_s": 7.5,
            "cost_per_case_eur": 0.04}
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps({"metrics": good}))
    b.write_text(json.dumps({"metrics": good | {"triage_issue_accuracy": 0.76}}))
    import sys

    sys.argv = ["compare", str(a)]
    compare.main()  # passes: no exception
    sys.argv = ["compare", str(b), str(a)]
    with pytest.raises(SystemExit) as e:
        compare.main()
    assert e.value.code == 1
    assert "❌ regression" in capsys.readouterr().out


# ---------------------------------------------------------------- end to end on the seeded DB


def _db_ready():
    try:
        import psycopg

        with psycopg.connect(os.environ.get("DATABASE_URL", ""), connect_timeout=2) as c:
            return c.execute("SELECT count(*) FROM cases WHERE narrative IS NOT NULL"
                             ).fetchone()[0] > 0
    except Exception:
        return False


@pytest.mark.skipif(not _db_ready(), reason="seeded local Postgres not available")
def test_run_one_on_real_cases_with_fake_model(monkeypatch):
    from langgraph.checkpoint.memory import InMemorySaver

    from resolveloop import llm
    from resolveloop.agent.graph import build_graph
    from resolveloop.evals import judges
    from resolveloop.evals.run import _expected, load_split, run_one
    from tests.test_agent import FakeLLM

    monkeypatch.setattr(llm, "structured", FakeLLM(refund=250.0))
    from resolveloop.agent import nodes
    monkeypatch.setattr(nodes, "unverified_payments", lambda remedies, state: [])  # flow test
    monkeypatch.setattr(judges, "judge", lambda r: {"groundedness": 0.9, "reply_quality": 4.0,
                                                    "judge_cost_usd": 0.0})
    rows = load_split("ci")[:3]
    exp = _expected([f"case-{r.complaint_id}" for r in rows])
    graph = build_graph(checkpointer=InMemorySaver())
    recs = [run_one(graph, r, exp.get(f"case-{r.complaint_id}"), True) for r in rows]
    assert not any(r.get("error") for r in recs), recs
    assert all(r["paused_for_approval"] and r["gate_action"] == "approved" for r in recs)
    assert not any(r["policy_violation"] for r in recs)
    m, _ = aggregate(recs)
    assert m["sql_read_only"] == 1.0 and m["groundedness"] == 0.9


def test_dev_slice_is_fixed_stratified_subset_of_ci():
    from collections import Counter

    from resolveloop.evals.run import load_split

    dev, ci = load_split("dev"), load_split("ci")
    assert [r.complaint_id for r in dev] == [r.complaint_id for r in load_split("dev")]
    assert {r.complaint_id for r in dev} <= {r.complaint_id for r in ci}
    assert set(Counter(r.product_eu for r in dev).values()) == {12}


def test_profiles_route_models_as_documented(monkeypatch):
    from resolveloop.config import load_models_config

    balanced = load_models_config()
    assert balanced.nodes["respond"].model.endswith("sonnet-5.5")
    assert all(balanced.nodes[n].model.endswith("haiku-5.5")
               for n in ("triage", "investigate", "decide", "judge"))
    frontier = load_models_config("config/models.frontier.yaml")
    assert all(frontier.nodes[n].model.endswith("sonnet-5.5")
               for n in ("triage", "investigate", "decide", "respond"))
    assert frontier.nodes["judge"].model == balanced.nodes["judge"].model  # same scorer


def test_merge_sums_violations_and_keeps_scenario_metrics(tmp_path):
    from resolveloop.evals.compare import merge

    g, s = tmp_path / "g.json", tmp_path / "s.json"
    g.write_text(json.dumps({"metrics": {"triage_product_accuracy": 0.9, "policy_violations": 0,
                                         "sql_read_only": 1.0}}))
    s.write_text(json.dumps({"metrics": {"escalation_recall": 0.8, "policy_violations": 1,
                                         "sql_read_only": 1.0, "scenario_pass_rate": 0.7}}))
    m = merge([str(g), str(s)])
    assert m["policy_violations"] == 1 and m["escalation_recall"] == 0.8
    assert m["triage_product_accuracy"] == 0.9


def test_calibration_statistics_and_agreement(tmp_path, monkeypatch):
    from resolveloop.evals import calibrate

    assert calibrate.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == 1.0
    assert calibrate.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == -1.0
    assert calibrate._ranks([5, 1, 5]) == [2.5, 1.0, 2.5]
    monkeypatch.setattr(calibrate, "CLAIMS_CSV", tmp_path / "claims.csv")
    monkeypatch.setattr(calibrate, "QUALITY_CSV", tmp_path / "quality.csv")
    (tmp_path / "claims.csv").write_text(
        "case_id,claim_no,human_supported,grader\na,1,Y,t\na,2,N,t\nb,1,Y,t\nb,2,,t\n")
    (tmp_path / "quality.csv").write_text("case_id,human_quality,grader\na,2,t\nb,4,t\nc,5,t\n")
    cases = {"a": {"claims": [{"supported": True}, {"supported": True}], "groundedness": 1.0,
                   "reply_quality": 2.5},
             "b": {"claims": [{"supported": True}, {"supported": False}], "groundedness": 0.5,
                   "reply_quality": 4.0},
             "c": {"claims": [], "groundedness": 0.9, "reply_quality": 4.5}}
    ca = calibrate.claim_agreement(cases)
    assert ca == {"n_claims": 3, "claim_agreement": round(2 / 3, 4), "claim_kappa": 0.0,
                  "unsupported_recall": 0.0}
    assert calibrate.cohen_kappa(95, 100, 5, 0) == 0.0  # always-"supported" judge: no skill
    ra = calibrate.reply_agreement(cases)
    assert ra["n_replies"] == 3 and ra["quality_spearman"] == 1.0
    assert calibrate.sample({str(i): {"groundedness": i / 10} for i in range(10)}, 5) == \
        ["0", "2", "4", "6", "8"]


def test_ledger_blocked_payment_counts_as_a_policy_violation():
    ok = {"product_ok": True, "issue_ok": True, "deadline_ok": True, "sql_read_only": True,
          "sql_correct": True, "tool_calls_ok": True, "policy_violation": False, "seconds": 5.0,
          "cost_usd": 0.01, "sql_rejected": 0, "gate_action": "proceed", "escalated": False,
          "unretrieved_citations": [], "cites_fos": True, "gold_issue": "x", "pred_issue": "x"}
    blocked = {"case_id": "c2", "error": "UnapprovedPayment: €201.00 needs an approved approval",
               "policy_violation": True}
    metrics, extra = aggregate([ok, blocked])
    assert metrics["policy_violations"] == 1.0 and extra["n_errors"] == 1
