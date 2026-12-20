"""The only code that writes money decisions. Runs as the owner role, called only from the gate.

`execute()` refuses to record a remedy whose total needs approval unless an approved
approval exists for the same run. This is a second, independent check behind
`policy.rules.gate()`: even a bug in the graph can't record an unapproved payment over €200.
"""

from __future__ import annotations

import os
from decimal import Decimal
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from resolveloop.config import REPO_ROOT  # noqa: F401  (loads .env)
from resolveloop.policy.rules import Remedy

# Deliberately its own constant, not policy.rules.APPROVAL_THRESHOLD_EUR: an independent
# backstop must not change when the gate's code changes. tests/test_bar.py keeps the two, the
# eval bar and the signed success criteria equal.
LEDGER_APPROVAL_LIMIT_EUR = Decimal("200.00")


class SelfApproval(PermissionError):
    """The approver is the person who filed the case (four-eyes rule)."""


class UnapprovedPayment(RuntimeError):
    pass


def _conn():
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def request_approval(thread_id: str, case_id: str, total: Decimal,
                     remedies: list[Remedy], requested_by: str | None = None) -> None:
    with _conn() as c:
        c.execute(
            "INSERT INTO approvals (thread_id, case_id, status, total_eur, remedies, requested_by)"
            " VALUES (%s, %s, 'pending', %s, %s, %s) ON CONFLICT (thread_id) DO NOTHING",
            (thread_id, case_id, total, Jsonb([r.model_dump(mode="json") for r in remedies]),
             requested_by))


def requested_by(thread_id: str) -> str | None:
    with _conn() as c:
        row = c.execute("SELECT requested_by FROM approvals WHERE thread_id=%s",
                        (thread_id,)).fetchone()
    return row["requested_by"] if row else None


def record_decision(thread_id: str, decision: str, approver: str, note: str = "",
                    approver_id: str | None = None) -> None:
    """Four-eyes (FP-RM-01 §2): the person who filed a case can't decide it. Enforced here as
    well as in the API, so bypassing the API doesn't bypass the rule. Runs with no filer
    (CLI, eval harness) are unaffected."""
    if decision not in {"approved", "denied"}:
        raise ValueError(decision)
    with _conn() as c:
        cur = c.execute(
            "UPDATE approvals SET status=%s, approver=%s, approver_id=%s, note=%s, "
            "decided_at=now() WHERE thread_id=%s AND status='pending' "
            "AND (requested_by IS NULL OR %s::text IS NULL OR requested_by <> %s::text)",
            (decision, approver, approver_id, note, thread_id, approver_id, approver_id))
        if cur.rowcount == 1:
            return
        row = c.execute("SELECT status, requested_by FROM approvals WHERE thread_id=%s",
                        (thread_id,)).fetchone()
    if row and row["status"] == "pending" and approver_id and row["requested_by"] == approver_id:
        raise SelfApproval(f"{approver_id} filed {thread_id} and cannot decide it")
    # Replaying the gate after a resume must not fail; a conflicting decision must.
    if not row or row["status"] != decision:
        raise LookupError(f"no pending approval for {thread_id}")


def approval_status(thread_id: str) -> str | None:
    with _conn() as c:
        row = c.execute("SELECT status FROM approvals WHERE thread_id=%s",
                        (thread_id,)).fetchone()
    return row["status"] if row else None


def execute(thread_id: str, case_id: str, remedies: list[Remedy]) -> list[dict[str, Any]]:
    payable = [r for r in remedies if r.kind in {"refund", "fee_reversal"} and r.amount_eur > 0]
    total = sum((r.amount_eur for r in payable), Decimal("0"))
    approval_ref = None
    if total > LEDGER_APPROVAL_LIMIT_EUR:
        if approval_status(thread_id) != "approved":
            raise UnapprovedPayment(f"{thread_id}: €{total} needs an approved approval")
        approval_ref = thread_id
    with _conn() as c:
        for r in payable:
            c.execute(
                "INSERT INTO remedies_executed (thread_id, case_id, kind, amount_eur, approval_ref)"
                " VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (thread_id, case_id, r.kind, r.amount_eur, approval_ref))
    return [{"kind": r.kind, "amount_eur": str(r.amount_eur), "approval_ref": approval_ref}
            for r in payable]


def pending(limit: int = 50) -> list[dict[str, Any]]:
    with _conn() as c:
        rows = c.execute(
            "SELECT a.thread_id, a.case_id, a.total_eur, a.remedies, a.requested_at, "
            "c.customer_id, c.received_date FROM approvals a "
            "LEFT JOIN cases c USING (case_id) WHERE a.status='pending' "
            "ORDER BY a.requested_at LIMIT %s", (limit,)).fetchall()
    return [{**r, "total_eur": str(r["total_eur"]), "requested_at": r["requested_at"].isoformat(),
             "received_date": r["received_date"].isoformat() if r["received_date"] else None}
            for r in rows]
