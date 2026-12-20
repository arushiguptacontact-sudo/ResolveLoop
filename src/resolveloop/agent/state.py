"""The state every node reads and writes."""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class CaseState(TypedDict, total=False):
    # input
    case_id: str
    customer_id: str
    received_date: str  # ISO date
    narrative: str  # already scrubbed
    filed_by: str  # user who filed it via the API (RBAC); absent for harness runs
    # triage (+ deadline computed by policy.rules, never by the model)
    triage: dict[str, Any]
    deadline: dict[str, str]
    # investigate
    sql_runs: Annotated[list[dict[str, Any]], operator.add]
    policy_hits: list[dict[str, Any]]
    # decide + gate
    remedies: list[dict[str, Any]]
    rationale: str
    gate: dict[str, Any]         # action, total_eur, reasons, approval (if any)
    executed: list[dict[str, Any]]
    # respond
    draft: dict[str, Any]
    # bookkeeping (appended by every node)
    usage: Annotated[list[dict[str, Any]], operator.add]
    timings: Annotated[list[dict[str, Any]], operator.add]
    errors: Annotated[list[str], operator.add]
