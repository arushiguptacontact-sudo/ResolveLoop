from decimal import Decimal

from resolveloop.datasets.cfpb import Complaint
from resolveloop.datasets.synth import build


def _c(issue, narrative, product="current_account", cid="123"):
    return Complaint(complaint_id=cid, date_received="2026-05-10", product_eu=product,
                     issue_eu=issue, cfpb_product="", cfpb_sub_product="", cfpb_issue="",
                     cfpb_sub_issue="", company_response="", timely="", narrative=narrative)


def test_deterministic():
    c = _c("purchase_dispute", "I was charged €250.00 for a laptop never delivered.")
    a, b = build(c), build(c)
    assert a.transactions == b.transactions and a.case == b.case


def test_key_transactions_exist_and_use_narrative_amount():
    s = build(_c("purchase_dispute", "Charged €250.00 twice for the same order.",
                 product="credit_card"))
    ids = {t["txn_id"] for t in s.transactions}
    keys = s.case["expected"]["key_txn_ids"]
    assert len(keys) == 2 and set(keys) <= ids  # "twice" -> duplicate charge
    assert {t["amount_eur"] for t in s.transactions if t["txn_id"] in keys} == {Decimal("250.00")}
    assert s.case["expected"]["key_amount_eur"] == "250.00"


def test_closed_account_and_promo():
    s = build(_c("account_opening_closing",
                 "Ferrow Bank closed my account and never paid the €400.00 bonus.",
                 product="savings_account"))
    exp = s.case["expected"]
    assert exp["account_status"] == "closed"
    assert exp["promo_id"] and s.promotions[0]["paid_at"] is None
    assert s.promotions[0]["amount_eur"] == Decimal("400.00")


def test_missing_incoming_transfer_is_pending():
    s = build(_c("payment_or_transfer", "My incoming transfer of €1000.00 is still missing."))
    assert s.case["expected"]["txn_status"] == "pending"


def test_all_rows_belong_to_one_customer():
    s = build(_c("fees_and_interest", "A €12.00 fee was charged.", product="credit_card"))
    cid = s.customer["customer_id"]
    assert {a["customer_id"] for a in s.accounts} == {cid}
    assert {t["customer_id"] for t in s.transactions} == {cid}


def test_fee_amount_comes_from_narrative_not_the_payment():
    s = build(_c("fees_and_interest", "My €2400.00 payment was a day late and I was charged "
                 "€59.00 interest.", product="credit_card"))
    fee = [t for t in s.transactions if t["txn_id"] in s.case["expected"]["key_txn_ids"]]
    assert [t["amount_eur"] for t in fee] == [Decimal("59.00")] and fee[0]["type"] == "interest"


def test_card_accounts_have_twelve_months_of_on_time_repayments():
    s = build(_c("fees_and_interest", "Charged €12.00.", product="credit_card"))
    reps = [t for t in s.transactions if t["type"] == "card_repayment"]
    assert len(reps) >= 12 and all(t["reference"] == "ON TIME" for t in reps)
