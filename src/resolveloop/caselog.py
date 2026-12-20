"""Case log: what came in, what the agent decided, what was paid and who approved it.

One row per agent run (thread), upserted by the API after /resolve and after /approve, and
listed by the console's Cases screen. The full run (evidence, policies, draft) stays in the
LangGraph checkpoint; this table is the index over it plus the audit fields. A failure to
write the log never fails the request: the case itself is already handled and checkpointed.
"""

from __future__ import annotations

import logging
import os
from decimal import Decimal
from typing import Any, Literal

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

log = logging.getLogger(__name__)

Status = Literal["completed", "escalated", "needs_approval", "approved", "denied"]
STATUSES: tuple[str, ...] = ("completed", "escalated", "needs_approval", "approved", "denied")


def status_of(result: dict[str, Any], pause: dict[str, Any] | None) -> Status:
    if pause:
        return "needs_approval"
    action = (result.get("gate") or {}).get("action")
    if action in ("approved", "denied"):
        return action
    return "escalated" if action == "escalate" else "completed"


def row_of(result: dict[str, Any], pause: dict[str, Any] | None, thread_id: str,
           metrics: dict[str, Any]) -> dict[str, Any]:
    """`pause` is the approval request when the run stopped at the gate (the gate step has
    not returned yet, so the proposed total is in the request, not in `gate`)."""
    triage = result.get("triage") or {}
    deadline = result.get("deadline") or {}
    gate = result.get("gate") or {}
    paid = sum((Decimal(str(e["amount_eur"])) for e in result.get("executed") or []),
               Decimal("0"))
    total = gate.get("total_eur") or (pause or {}).get("total_eur")
    return {
        "thread_id": thread_id,
        "case_id": result["case_id"],
        "customer_id": result["customer_id"],
        "source": "new" if result["case_id"].startswith("adhoc-") else "seeded",
        "received_date": result["received_date"],
        "status": status_of(result, pause),
        "outcome": (result.get("draft") or {}).get("outcome"),
        "product": triage.get("product"),
        "issue": triage.get("issue"),
        "flags": Jsonb(triage.get("flags") or []),
        "deadline_type": deadline.get("type"),
        "due_date": deadline.get("due_date"),
        "total_eur": Decimal(str(total)) if total is not None else None,
        "paid_eur": paid,
        "cost_usd": metrics.get("cost_usd"),
        "seconds": metrics.get("seconds"),
        "filed_by": result.get("filed_by"),
    }


_UPSERT = """
INSERT INTO case_runs (thread_id, case_id, customer_id, source, received_date, status, outcome,
    product, issue, flags, deadline_type, due_date, total_eur, paid_eur, cost_usd, seconds,
    filed_by)
VALUES (%(thread_id)s, %(case_id)s, %(customer_id)s, %(source)s, %(received_date)s, %(status)s,
    %(outcome)s, %(product)s, %(issue)s, %(flags)s, %(deadline_type)s, %(due_date)s,
    %(total_eur)s, %(paid_eur)s, %(cost_usd)s, %(seconds)s, %(filed_by)s)
ON CONFLICT (thread_id) DO UPDATE SET
    status = EXCLUDED.status, outcome = EXCLUDED.outcome, paid_eur = EXCLUDED.paid_eur,
    total_eur = COALESCE(EXCLUDED.total_eur, case_runs.total_eur),
    cost_usd = EXCLUDED.cost_usd, seconds = EXCLUDED.seconds, updated_at = now()
"""


def record(result: dict[str, Any], pause: dict[str, Any] | None, thread_id: str,
           metrics: dict[str, Any]) -> None:
    try:
        with psycopg.connect(os.environ["DATABASE_URL"]) as c:
            c.execute(_UPSERT, row_of(result, pause, thread_id, metrics))
    except Exception:  # the case is handled and checkpointed; the log is best-effort
        log.exception("case log write failed for %s", thread_id)


def list_runs(status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    """Newest first, joined with the approval decision where there was one."""
    where, params = "", [limit]
    if status:
        where, params = "WHERE r.status = %s", [status, limit]
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as c:
        rows = c.execute(
            "SELECT r.*, a.approver, a.approver_id, a.note AS decision_note, a.decided_at, "
            "u.display_name AS filed_by_name "
            "FROM case_runs r LEFT JOIN approvals a USING (thread_id) "
            "LEFT JOIN app_users u ON u.user_id = r.filed_by "
            f"{where} ORDER BY r.created_at DESC LIMIT %s", params).fetchall()
    out = []
    for r in rows:
        out.append({k: (v.isoformat() if hasattr(v, "isoformat") else
                        str(v) if isinstance(v, Decimal) else v) for k, v in r.items()})
    return out


def customers(limit: int = 100) -> list[dict[str, Any]]:
    """Customers a handler can file a new complaint for, scenario customers first, each with
    their products and one example complaint (synthetic on the live demo)."""
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as c:
        rows = c.execute(
            "SELECT cu.customer_id, "
            "  (SELECT array_agg(DISTINCT a.product ORDER BY a.product) FROM accounts a "
            "   WHERE a.customer_id = cu.customer_id) AS products, "
            "  (SELECT ca.case_id FROM cases ca WHERE ca.customer_id = cu.customer_id "
            "   ORDER BY ca.case_id LIMIT 1) AS example_case_id, "
            "  (SELECT ca.narrative FROM cases ca WHERE ca.customer_id = cu.customer_id "
            "   ORDER BY ca.case_id LIMIT 1) AS example_complaint "
            "FROM customers cu "
            "ORDER BY (cu.customer_id LIKE 'cus-sc-%%') DESC, cu.customer_id LIMIT %s",
            (limit,)).fetchall()
    return [dict(r) | {"products": r["products"] or []} for r in rows]
