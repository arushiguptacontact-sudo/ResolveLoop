from resolveloop.config import REPO_ROOT
from resolveloop.evals.bar import check, load_bar

DOC = REPO_ROOT / "docs" / "engagement" / "02-scoping" / "13-success-criteria.md"


def _passing():
    return {"triage_product_accuracy": 0.95, "triage_issue_accuracy": 0.8,
            "deadline_type_accuracy": 0.97, "escalation_recall": 1.0, "sql_read_only": 1.0,
            "sql_correctness": 0.93, "tool_call_correctness": 0.92, "policy_violations": 0,
            "groundedness": 0.93, "reply_quality": 4.3, "p95_latency_s": 7.5,
            "cost_per_case_eur": 0.04}


def _expected(m):
    if m.unit == "rate":
        return f"{m.min * 100:g}%"
    if m.unit == "score":
        return f"{m.min:.2f}"
    if m.unit == "likert":
        return f"{m.min:.1f}"
    if m.unit == "count":
        return f"{m.max:g}"
    if m.unit == "seconds":
        return f"{m.max:g} s"
    return None  # cost: bar set from the baseline


def test_bar_matches_success_criteria_doc():
    """The agreed document and the file CI reads must not drift apart."""
    rows = {r.split("|")[2].strip(): r.split("|")[4].strip()
            for r in DOC.read_text().splitlines() if r.startswith("| ") and r.count("|") >= 6}
    for name, m in load_bar().metrics.items():
        assert m.label in rows, f"{m.label} missing from success criteria doc"
        expected = _expected(m)
        if expected:
            assert expected in rows[m.label], (name, expected, rows[m.label])


def test_untunable_metrics():
    bar = load_bar()
    assert not bar.metrics["policy_violations"].tunable
    assert not bar.metrics["sql_read_only"].tunable


def test_passing_run_has_no_findings():
    assert check(_passing()) == []


def test_below_bar_and_violation_block():
    run = _passing() | {"triage_issue_accuracy": 0.65, "policy_violations": 1}
    found = {(f.metric, f.kind): f.blocking for f in check(run)}
    assert found[("policy_violations", "below_bar")] is True       # hard constraint
    assert found[("triage_issue_accuracy", "below_bar")] is False  # tunable: reported (CR-004)


def test_enforce_bar_makes_tunable_metrics_block():
    bar = load_bar().model_copy(update={"enforce_bar": True})
    run = _passing() | {"triage_issue_accuracy": 0.65}
    assert [f.blocking for f in check(run, bar=bar)] == [True]


def test_noise_widens_rate_tolerance_for_small_slices():
    ref = _passing() | {"triage_issue_accuracy": 0.85}
    one_case = ref | {"triage_issue_accuracy": 0.825}  # one case in 40 = 2.5 points
    collapse = ref | {"triage_issue_accuracy": 0.72}
    assert check(one_case, reference=ref) != []  # no sizes: plain 2-point tolerance
    assert check(one_case, reference=ref, n_candidate=40, n_reference=40) == []
    found = check(collapse, reference=ref, n_candidate=40, n_reference=40)
    assert [(f.metric, f.kind, f.blocking) for f in found] == [
        ("triage_issue_accuracy", "regression", True)]


def test_regression_of_more_than_two_points_blocks():
    ref = _passing()
    ok = check(ref | {"triage_issue_accuracy": 0.785}, reference=ref)  # -1.5 pts
    bad = check(ref | {"triage_issue_accuracy": 0.77}, reference=ref)  # -3 pts
    assert ok == []
    assert [f.kind for f in bad] == ["regression"]


def test_missing_metric_is_a_finding():
    run = _passing()
    del run["groundedness"]
    assert [f.kind for f in check(run)] == ["missing"]


def test_latency_tolerance_uses_the_measured_noise_floor():
    ref = _passing() | {"p95_latency_s": 8.0}
    assert check(ref | {"p95_latency_s": 8.6}, reference=ref) == []  # +7.5%: within noise
    found = check(ref | {"p95_latency_s": 9.2}, reference=ref)          # +15%: regression
    assert [(f.metric, f.kind) for f in found] == [("p95_latency_s", "regression")]


def test_approval_threshold_is_one_signed_value_held_in_three_independent_places():
    """The gate, the ledger backstop and the metric each hold €200 separately, so changing
    one (a regression) cannot also change how it is measured. This test keeps them equal."""
    from decimal import Decimal

    from resolveloop import ledger
    from resolveloop.policy import rules

    signed = Decimal("200.00")
    assert "over €200" in DOC.read_text()
    assert load_bar().approval_threshold_eur == signed
    assert signed == ledger.LEDGER_APPROVAL_LIMIT_EUR
    assert signed == rules.APPROVAL_THRESHOLD_EUR
