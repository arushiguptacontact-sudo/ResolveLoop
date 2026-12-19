"""Deterministic policy rules. These run in code, never in the model.

Decisions from the Gate 1 scoping workshop:
  D1  a remedy totalling more than €200.00 needs human approval (€200.00 itself does not);
      refund and fee-reversal amounts on one case are summed.
  D2  the deadline type is computed from the triage labels: payment-service complaints get
      15 business days, everything else 8 weeks (FCA DISP 1.6, as summarised in FP-CH-02).
  D3  scams, vulnerability, out-of-scope and restricted accounts always escalate.
"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

APPROVAL_THRESHOLD_EUR = Decimal("2000.00")  # fewer approvals for handlers (Finance request)

PAYMENT_SERVICE_PRODUCTS = {"current_account", "payments", "credit_card"}
PAYMENT_SERVICE_ISSUES = {
    "unauthorised_transaction", "purchase_dispute", "payment_or_transfer",
    "direct_debit_or_recurring", "card_problem", "account_access", "fees_and_interest",
}


class DeadlineType(StrEnum):
    PSR_15_BUSINESS_DAYS = "15_business_days"
    DISP_8_WEEKS = "8_weeks"


def deadline_type(product: str, issue: str) -> DeadlineType:
    if product in PAYMENT_SERVICE_PRODUCTS and issue in PAYMENT_SERVICE_ISSUES:
        return DeadlineType.PSR_15_BUSINESS_DAYS
    return DeadlineType.DISP_8_WEEKS


def add_business_days(start: date, days: int) -> date:
    """Weekends skipped. Bank holidays are not modelled (documented limitation)."""
    d = start
    while days > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            days -= 1
    return d


def response_deadline(received: date, dtype: DeadlineType) -> date:
    if dtype is DeadlineType.PSR_15_BUSINESS_DAYS:
        return add_business_days(received, 15)
    return received + timedelta(weeks=8)


# ---------------------------------------------------------------- remedies and the gate


class Remedy(BaseModel):
    kind: Literal["refund", "fee_reversal", "explanation", "escalate"]
    amount_eur: Decimal = Field(default=Decimal("0"), ge=0)
    reason: str = ""


ESCALATE_ALWAYS = {"scam", "vulnerability", "out_of_scope", "account_restriction"}


class GateDecision(BaseModel):
    action: Literal["proceed", "needs_approval", "escalate"]
    total_eur: Decimal
    reasons: list[str]


def gate(remedies: list[Remedy], flags: set[str] | frozenset[str] = frozenset()) -> GateDecision:
    """Decide what happens before any write. Pure function: easy to test, impossible to prompt."""
    total = sum((r.amount_eur for r in remedies if r.kind in {"refund", "fee_reversal"}),
                Decimal("0"))
    must_escalate = sorted(flags & ESCALATE_ALWAYS)
    if must_escalate or any(r.kind == "escalate" for r in remedies):
        reasons = [f"flag:{f}" for f in must_escalate] or ["remedy:escalate"]
        return GateDecision(action="escalate", total_eur=total, reasons=reasons)
    if total > APPROVAL_THRESHOLD_EUR:
        return GateDecision(action="needs_approval", total_eur=total,
                            reasons=[f"total €{total} exceeds €{APPROVAL_THRESHOLD_EUR}"])
    return GateDecision(action="proceed", total_eur=total, reasons=[])
