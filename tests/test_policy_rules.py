from datetime import date
from decimal import Decimal

import pytest

from resolveloop.policy.rules import (
    DeadlineType,
    Remedy,
    add_business_days,
    deadline_type,
    gate,
    response_deadline,
)


def refund(x):
    return Remedy(kind="refund", amount_eur=Decimal(x))


@pytest.mark.parametrize("amounts,action", [
    (["200.00"], "proceed"),          # exactly the threshold passes (D1)
    (["200.01"], "needs_approval"),   # one cent over pauses
    (["201"], "needs_approval"),
    (["150", "60"], "needs_approval"),  # summed across remedies
    ([], "proceed"),
])
def test_gate_threshold(amounts, action):
    assert gate([refund(a) for a in amounts]).action == action


def test_fee_reversal_counts_towards_threshold():
    d = gate([refund("150"), Remedy(kind="fee_reversal", amount_eur=Decimal("60"))])
    assert d.action == "needs_approval" and d.total_eur == Decimal("210")


def test_escalation_flags_override_small_refunds():
    d = gate([refund("10")], flags={"scam"})
    assert d.action == "escalate" and d.reasons == ["flag:scam"]
    assert gate([Remedy(kind="escalate")]).action == "escalate"


def test_negative_amount_rejected():
    with pytest.raises(ValueError):
        Remedy(kind="refund", amount_eur=Decimal("-5"))


@pytest.mark.parametrize("product,issue,expected", [
    ("current_account", "payment_or_transfer", DeadlineType.PSR_15_BUSINESS_DAYS),
    ("credit_card", "purchase_dispute", DeadlineType.PSR_15_BUSINESS_DAYS),
    ("credit_card", "credit_application", DeadlineType.DISP_8_WEEKS),
    ("personal_loan", "repayment_difficulty", DeadlineType.DISP_8_WEEKS),
    ("savings_account", "payment_or_transfer", DeadlineType.DISP_8_WEEKS),
])
def test_deadline_type(product, issue, expected):
    assert deadline_type(product, issue) is expected


def test_business_days_skip_weekends():
    friday = date(2026, 12, 18)
    assert add_business_days(friday, 1) == date(2026, 12, 21)  # Monday
    assert response_deadline(friday, DeadlineType.PSR_15_BUSINESS_DAYS) == date(2027, 1, 8)
    assert response_deadline(friday, DeadlineType.DISP_8_WEEKS) == date(2027, 2, 12)
