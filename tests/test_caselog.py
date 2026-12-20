from resolveloop.caselog import row_of, status_of

BASE = {"case_id": "adhoc-1a2b", "customer_id": "cus-x", "received_date": "2026-12-20",
        "triage": {"product": "credit_card", "issue": "purchase_dispute", "flags": []},
        "deadline": {"type": "15_business_days", "due_date": "2027-01-12"}}


def test_status_follows_the_gate():
    assert status_of(BASE | {"gate": {"action": "proceed"}}, None) == "completed"
    assert status_of(BASE | {"gate": {"action": "escalate"}}, None) == "escalated"
    assert status_of(BASE | {"gate": {"action": "approved"}}, None) == "approved"
    assert status_of(BASE | {"gate": {"action": "denied"}}, None) == "denied"
    assert status_of(BASE, {"total_eur": "201.00"}) == "needs_approval"


def test_row_takes_the_paused_total_and_sums_payments():
    paused = row_of(BASE, {"total_eur": "201.00"}, "t1", {"cost_usd": 0.01, "seconds": 9.5})
    assert paused["source"] == "new" and str(paused["total_eur"]) == "201.00"
    assert paused["paid_eur"] == 0 and paused["status"] == "needs_approval"
    done = row_of(BASE | {"gate": {"action": "approved", "total_eur": "201.00"},
                          "executed": [{"amount_eur": "200.00"}, {"amount_eur": "1.00"}],
                          "draft": {"outcome": "upheld"}}, None, "t1", {})
    assert str(done["paid_eur"]) == "201.00" and done["outcome"] == "upheld"
