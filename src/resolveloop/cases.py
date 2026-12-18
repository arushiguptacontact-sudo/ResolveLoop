"""Load a seeded case: customer, received date and scrubbed narrative from the owner-only
`cases` table (works the same locally and on Cloud Run)."""

from __future__ import annotations

import os

import psycopg

from resolveloop.agent.state import CaseState


def load_case(case_id: str) -> CaseState:
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        row = conn.execute("SELECT customer_id, received_date, narrative FROM cases "
                           "WHERE case_id = %s", (case_id,)).fetchone()
    if not row:
        raise KeyError(case_id)
    customer_id, received, narrative = row
    if not narrative:
        raise KeyError(f"{case_id} has no narrative; rerun `make seed`")
    return CaseState(case_id=case_id, customer_id=customer_id,
                     received_date=received.isoformat(), narrative=narrative)
