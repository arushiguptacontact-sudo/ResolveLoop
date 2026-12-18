"""Synthetic Ferrow customers, accounts and transactions, seeded per complaint.

Each complaint gets one customer with ~90 days of ordinary activity plus the
"key" records its complaint is about (a disputed purchase, a fee, a duplicate
loan collection, an unpaid bonus...). The key record IDs are stored in
`cases.expected` so the SQL lookup can be scored: did the query surface them?

Deterministic: the same complaint always produces the same data.
"""

from __future__ import annotations

import hashlib
import random
import re
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from resolveloop.datasets.cfpb import Complaint

AMOUNT = re.compile(r"€([\d,]+(?:\.\d{1,2})?)")
PROMO = re.compile(r"\b(bonus|promotion(?:al)?|reward|sign[- ]?up offer)\b", re.I)
CLOSED = re.compile(r"\b(clos(?:e|ed|ing|ure)|shut down|terminated)\b", re.I)
RESTRICTED = re.compile(r"\b(frozen|freeze|restricted|locked|banned|blocked|hold)\b", re.I)
DUPLICATE = re.compile(r"\b(twice|double[d]?|duplicate[d]?|again|another)\b", re.I)
MISSING = re.compile(r"\b(not (?:been )?received|missing|never (?:arrived|received)|"
                     r"not available|still waiting|hasn't arrived|has not arrived)\b", re.I)
RETURNED = re.compile(r"\b(returned|rejected|bounced)\b", re.I)
INCOMING = re.compile(r"\b(deposit(?:ed)?|incoming|received a|transfer(?:red)? (?:to|into) my)\b",
                      re.I)

GROCERS = ["Grocery store", "Supermarket", "Bakery", "Pharmacy", "Coffee shop"]
DAILY = ["Rail ticket", "Streaming service", "Mobile phone bill", "Restaurant", "Fuel station"]
COUNTRIES = ["NL", "DE", "GB", "IE"]


@dataclass
class SynthCase:
    customer: dict
    accounts: list[dict]
    transactions: list[dict]
    promotions: list[dict] = field(default_factory=list)
    case: dict = field(default_factory=dict)


def _rng(complaint_id: str) -> random.Random:
    return random.Random(int(hashlib.sha256(complaint_id.encode()).hexdigest()[:16], 16))


def _amounts(text: str) -> list[Decimal]:
    out = []
    for m in AMOUNT.finditer(text):
        try:
            v = Decimal(m.group(1).replace(",", ""))
        except ArithmeticError:
            continue
        if Decimal("0.5") <= v <= Decimal("100000"):
            out.append(v.quantize(Decimal("0.01")))
    return out


def _received(c: Complaint) -> date:
    try:
        return date.fromisoformat(c.date_received[:10])
    except ValueError:
        return date(2026, 6, 1)


class _Builder:
    def __init__(self, c: Complaint):
        self.c = c
        self.rng = _rng(c.complaint_id)
        self.received = _received(c)
        self.cid = f"cus-{hashlib.sha256(c.complaint_id.encode()).hexdigest()[:10]}"
        self.accounts: list[dict] = []
        self.txns: list[dict] = []
        self.promos: list[dict] = []
        self.key_txn_ids: list[str] = []

    # -- helpers
    def ts(self, days_before: int) -> datetime:
        d = self.received - timedelta(days=days_before)
        return datetime.combine(d, time(self.rng.randint(7, 21), self.rng.randint(0, 59)),
                                tzinfo=UTC)

    def account(self, product: str, status: str = "open", opened_days: int = 700) -> dict:
        acc = {"account_id": f"acc-{self.cid[4:]}-{len(self.accounts) + 1}",
               "customer_id": self.cid, "product": product, "status": status,
               "opened_at": self.received - timedelta(days=opened_days), "closed_at": None,
               "balance_eur": Decimal(self.rng.randint(150, 4500))}
        self.accounts.append(acc)
        return acc

    def txn(self, acc: dict, days_before: int, amount, direction: str, type_: str,
            merchant: str | None, status: str = "posted", fee: bool = False,
            key: bool = False, reference: str | None = None) -> dict:
        t = {"txn_id": f"txn-{self.cid[4:]}-{len(self.txns) + 1:03d}",
             "account_id": acc["account_id"], "customer_id": self.cid,
             "ts": self.ts(days_before),
             "amount_eur": Decimal(str(amount)).quantize(Decimal("0.01")),
             "direction": direction, "type": type_, "merchant": merchant, "status": status,
             "fee_flag": fee, "reference": reference}
        self.txns.append(t)
        if key:
            self.key_txn_ids.append(t["txn_id"])
        return t

    def code(self) -> str:
        return f"{self.rng.randint(0, 0xFFFF):04X}"

    # -- ordinary activity
    def background(self, acc: dict) -> None:
        for month in range(3):
            self.txn(acc, 5 + 30 * month, self.rng.choice([2150, 2480, 2900, 3300]), "credit",
                     "transfer_in", "Employer payroll", reference="SALARY")
            self.txn(acc, 3 + 30 * month, self.rng.choice([850, 1100, 1350]), "debit",
                     "transfer_out", "Landlord", reference="RENT")
        for _ in range(self.rng.randint(14, 22)):
            self.txn(acc, self.rng.randint(1, 90), round(self.rng.uniform(3, 95), 2), "debit",
                     "card_payment", self.rng.choice(GROCERS + DAILY))

    def repayment_history(self, acc: dict, product: str) -> None:
        """12 months of on-time repayments, so rules like FP-FE-02 §3 (no late payments in the
        previous 12 months) can be checked from the data."""
        kind = "card_repayment" if product == "credit_card" else "loan_repayment"
        amount = Decimal(self.rng.choice(["150.00", "220.00", "310.00", "480.00"]))
        for month in range(1, 13):
            self.txn(acc, 30 * month + 2, amount, "credit", kind, "Ferrow Bank",
                     reference="ON TIME")


def build(c: Complaint) -> SynthCase:
    b = _Builder(c)
    text = c.narrative
    amounts = _amounts(text)
    key_amount = amounts[0] if amounts else Decimal(
        b.rng.choice(["19.99", "49.00", "120.00", "350.00", "780.00"]))
    product, issue = c.product_eu, c.issue_eu

    current = b.account("current_account")
    primary = current if product == "current_account" else b.account(
        product, opened_days=b.rng.randint(120, 900))
    b.background(current)
    if product in {"credit_card", "personal_loan"}:
        b.repayment_history(primary, product)
    pay_type = "transfer_out" if product == "payments" else "card_payment"
    status_note = None

    if issue == "unauthorised_transaction":
        n = 1 if key_amount < 100 else b.rng.randint(1, 3)
        parts = [key_amount / n] * n
        merchant = f"Unknown merchant {b.code()}"
        for i, part in enumerate(parts):
            b.txn(primary, 12 + i, part, "debit", pay_type, merchant, key=True)

    elif issue == "purchase_dispute":
        merchant = f"Online merchant {b.code()}"
        copies = 2 if DUPLICATE.search(text) else 1
        for i in range(copies):
            b.txn(primary, 30 - i, key_amount, "debit", "card_payment", merchant, key=True)

    elif issue == "fees_and_interest":
        # The fee is usually the small amount in the text (a €2,400 payment is not the fee).
        small = [a for a in amounts if a <= 150]
        fee = small[0] if small else Decimal(b.rng.choice(["2.50", "12.00", "15.00"]))
        kind = "interest" if product in {"credit_card", "personal_loan"} and "interest" in \
            text.lower() else "fee"
        b.txn(primary, 9, fee, "debit", kind, "Ferrow Bank", fee=True, key=True)

    elif issue == "payment_or_transfer":
        incoming = bool(INCOMING.search(text))
        status = "pending" if MISSING.search(text) else "returned" if RETURNED.search(text) \
            else "posted"
        b.txn(primary, 14, key_amount, "credit" if incoming else "debit",
              "transfer_in" if incoming else "transfer_out",
              "External bank" if incoming else f"Payee {b.code()}", status=status, key=True)
        status_note = status

    elif issue == "direct_debit_or_recurring":
        merchant = f"Subscription {b.code()}"
        monthly = key_amount if key_amount <= 500 else Decimal("29.99")
        kind = "direct_debit" if product == "current_account" else "card_payment"
        for m in range(3):
            b.txn(primary, 8 + 30 * m, monthly, "debit", kind, merchant, key=(m == 0))

    elif issue == "account_access":
        primary["status"] = "restricted"
        b.txn(primary, 20, key_amount, "credit", "transfer_in", "External bank", key=True)

    elif issue == "account_opening_closing":
        if CLOSED.search(text):
            primary["status"] = "closed"
            primary["closed_at"] = b.received - timedelta(days=10)
            primary["balance_eur"] = key_amount
        b.txn(primary, 40, key_amount, "credit", "transfer_in", "External bank", key=True)

    elif issue == "card_problem":
        merchant = b.rng.choice(GROCERS + DAILY)
        for i in range(2):
            b.txn(primary, 4 + i, round(b.rng.uniform(8, 90), 2), "debit", "card_payment",
                  merchant, status="declined", key=True)

    elif issue == "repayment_difficulty":
        monthly = key_amount if key_amount <= 1500 else Decimal("180.00")
        kind = "loan_repayment" if product == "personal_loan" else "card_repayment"
        for m in range(3):
            b.txn(primary, 6 + 30 * m, monthly, "credit", kind, "Ferrow Bank", key=(m == 0))
        if DUPLICATE.search(text):
            b.txn(current, 5, monthly, "debit", "direct_debit", "Ferrow Bank loan", key=True)

    elif issue == "credit_application":
        primary["opened_at"] = b.received - timedelta(days=b.rng.randint(3, 25))

    elif issue == "terms_service_marketing" and "fee" in text.lower():
        b.txn(primary, 9, min(key_amount, Decimal("25")), "debit", "fee", "Ferrow Bank",
              fee=True, key=True)

    promo_id = None
    if PROMO.search(text):
        promo_id = f"promo-{b.cid[4:]}"
        bonus = key_amount
        deposit = max(amounts[1:2] or [bonus * 2])
        dep = b.txn(primary, 55, deposit, "credit", "transfer_in", "External bank", key=True,
                    reference="PROMO QUALIFYING DEPOSIT")
        b.promos.append({"promo_id": promo_id, "customer_id": b.cid,
                         "account_id": primary["account_id"],
                         "name": "Welcome bonus", "conditions": {
                             "min_deposit_eur": str(deposit), "within_days": 30},
                         "conditions_met_at": dep["ts"].date(), "paid_at": None,
                         "amount_eur": bonus})

    customer = {"customer_id": b.cid, "name_token": f"Customer {b.cid[4:8]}",
                "country": b.rng.choice(COUNTRIES), "vulnerable_flag": False,
                "created_at": b.received - timedelta(days=800)}
    expected = {
        "key_txn_ids": b.key_txn_ids,
        "key_amount_eur": str(key_amount),
        "primary_account_id": primary["account_id"],
        "account_status": primary["status"],
        "promo_id": promo_id,
        "txn_status": status_note,
    }
    case = {"case_id": f"case-{c.complaint_id}", "complaint_id": c.complaint_id,
            "customer_id": b.cid, "received_date": b.received, "expected": expected,
            "narrative": c.narrative}
    return SynthCase(customer, b.accounts, b.txns, b.promos, case)
