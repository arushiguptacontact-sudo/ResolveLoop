"""HTTP API.

    uv run uvicorn resolveloop.api.main:app --port 8000

POST /resolve              run a complaint; returns `completed` or `needs_approval`
GET  /cases?status=pending approval queue (reviewer console)
GET  /cases?status=all     case log, newest first (also completed/escalated/approved/denied)
GET  /customers            customers a handler can file a new complaint for
GET  /cases/{thread_id}    a paused case's evidence and proposed remedies
GET  /console/             the reviewer console (static build of console/)
POST /approve/{thread_id}  approve or deny a paused case; it resumes and completes
GET  /me                  who the API key belongs to: name, role, permissions (RBAC, ADR 0012)
GET  /health              liveness + database check (no API key; /healthz locally)
GET  /                    redirects to the reviewer console
"""

from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Any, Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from resolveloop import caselog, ledger
from resolveloop.agent.graph import build_graph, paused, resume, run_case, summarise
from resolveloop.agent.state import CaseState
from resolveloop.cases import load_case
from resolveloop.config import REPO_ROOT
from resolveloop.datasets.cfpb import clean_narrative
from resolveloop.rbac import Principal, require
from resolveloop.tracing import setup_tracing


def _checkpointer():
    """Postgres checkpointer so a case paused for approval survives restarts and scale-to-zero."""
    from langgraph.checkpoint.postgres import PostgresSaver
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool

    # Serverless Postgres (Neon) suspends after ~5 idle minutes and drops open connections, so
    # test each connection on checkout and retire idle ones before the database does (I27).
    pool = ConnectionPool(os.environ["DATABASE_URL"], max_size=5, open=True,
                          check=ConnectionPool.check_connection, max_idle=120,
                          kwargs={"autocommit": True, "prepare_threshold": 0,
                                  "row_factory": dict_row})
    saver = PostgresSaver(pool)
    saver.setup()
    return saver, pool


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_tracing()
    saver, pool = _checkpointer()
    app.state.graph = build_graph(checkpointer=saver)
    try:
        yield
    finally:
        pool.close()


app = FastAPI(title="ResolveLoop", version="0.3.0", lifespan=lifespan,
              description="Complaint-resolution agent for Ferrow Bank (fictional).")


# RBAC dependencies (resolveloop/rbac.py holds the role -> permission matrix).
CanRead = Annotated[Principal, Depends(require("case:read"))]
CanFile = Annotated[Principal, Depends(require("case:file"))]
CanDecide = Annotated[Principal, Depends(require("approval:decide"))]


class ResolveRequest(BaseModel):
    case_id: str | None = Field(None, description="A seeded case, e.g. case-21470286")
    customer_id: str | None = None
    narrative: str | None = Field(None, max_length=8000)
    received_date: date | None = None

    @model_validator(mode="after")
    def one_input(self):
        if not self.case_id and not (self.customer_id and self.narrative):
            raise ValueError("give case_id, or customer_id + narrative")
        return self


class ApproveRequest(BaseModel):
    # No approver field: the approver is whoever the API key belongs to (RBAC).
    decision: Literal["approved", "denied"]
    note: str = Field("", max_length=1000)


class CaseResult(BaseModel):
    status: Literal["completed", "needs_approval"]
    case_id: str
    thread_id: str
    triage: dict[str, Any]
    deadline: dict[str, str]
    evidence: dict[str, Any]
    remedies: list[dict[str, Any]] = []
    gate: dict[str, Any] = {}
    executed: list[dict[str, Any]] = []
    draft: dict[str, Any] | None = None
    approval_request: dict[str, Any] | None = None
    metrics: dict[str, Any]


def _result(r: CaseState) -> CaseResult:
    pause = paused(r)
    last_sql = (r.get("sql_runs") or [{}])[-1]
    return CaseResult(
        status="needs_approval" if pause else "completed",
        case_id=r["case_id"],
        thread_id=(pause or {}).get("thread_id") or r.get("gate", {}).get("thread_id", ""),
        triage=r.get("triage", {}), deadline=r.get("deadline", {}),
        evidence={"sql": last_sql.get("sql"), "sql_ok": last_sql.get("ok"),
                  "rows": (last_sql.get("rows") or [])[:20],
                  "policies": [h["citation"] for h in r.get("policy_hits", [])]},
        remedies=r.get("remedies", []), gate=r.get("gate", {}), executed=r.get("executed", []),
        draft=r.get("draft"), approval_request=pause, metrics=summarise(r))


@app.get("/health")
@app.get("/healthz")  # Cloud Run's run.app domain intercepts /healthz; use /health there
def healthz() -> dict[str, str]:
    try:
        with psycopg.connect(os.environ["DATABASE_URL_RO"], connect_timeout=3) as conn:
            conn.execute("SELECT 1")
        db = "ok"
    except Exception:
        db = "unavailable"
    return {"status": "ok" if db == "ok" else "degraded", "db": db}


@app.get("/me")
def me(p: CanRead) -> dict[str, Any]:
    return {"user_id": p.user_id, "name": p.name, "role": p.role,
            "permissions": sorted(p.permissions)}


@app.post("/resolve", response_model=CaseResult)
async def resolve(req: ResolveRequest, p: CanFile) -> CaseResult:
    if req.case_id:
        try:
            state = load_case(req.case_id)
        except KeyError as e:
            raise HTTPException(404, f"unknown case: {e}") from e
    else:
        state = CaseState(case_id=f"adhoc-{secrets.token_hex(4)}", customer_id=req.customer_id,
                          received_date=(req.received_date or date.today()).isoformat(),
                          narrative=clean_narrative(req.narrative))
    state["filed_by"] = p.user_id
    result = await run_in_threadpool(run_case, state, app.state.graph)
    return await _logged(result)


async def _logged(result: CaseState) -> CaseResult:
    res = _result(result)
    await run_in_threadpool(caselog.record, result, res.approval_request, res.thread_id,
                            res.metrics)
    return res


CaseFilter = Literal["pending", "all", "completed", "escalated", "needs_approval", "approved",
                     "denied"]


@app.get("/cases", dependencies=[Depends(require("case:read"))])
def cases(status: CaseFilter = "pending", limit: int = 50) -> list[dict[str, Any]]:
    """`pending` is the approval queue; anything else lists the case log, newest first."""
    if status == "pending":
        return ledger.pending(limit=min(limit, 200))
    return caselog.list_runs(None if status == "all" else status, limit=min(limit, 500))


@app.get("/customers", dependencies=[Depends(require("case:read"))])
def customers(limit: int = 100) -> list[dict[str, Any]]:
    return caselog.customers(limit=min(limit, 500))


@app.get("/cases/{thread_id}", dependencies=[Depends(require("case:read"))])
def case_detail(thread_id: str) -> dict[str, Any]:
    """Everything a reviewer needs to decide: read from the paused run's checkpoint."""
    snap = app.state.graph.get_state({"configurable": {"thread_id": thread_id}})
    v = snap.values if snap else {}
    if not v:
        raise HTTPException(404, "unknown case")
    ok = [r for r in v.get("sql_runs", []) if r.get("ok")]
    return {
        "thread_id": thread_id,
        "case_id": v.get("case_id"),
        "received_date": v.get("received_date"),
        "narrative": v.get("narrative"),
        "triage": v.get("triage", {}),
        "deadline": v.get("deadline", {}),
        "evidence": {"sql": ok[-1]["sql"] if ok else None,
                     "rows": (ok[-1]["rows"] if ok else [])[:50]},
        "policies": [{"citation": h["citation"], "title": h["title"], "text": h["text"]}
                     for h in v.get("policy_hits", [])],
        "remedies": v.get("remedies", []),
        "rationale": v.get("rationale", ""),
        "approval_status": ledger.approval_status(thread_id),
        "paused": bool(snap.next),
        "customer_id": v.get("customer_id"),
        "gate": v.get("gate", {}),
        "executed": v.get("executed", []),
        "draft": v.get("draft"),
        "filed_by": ledger.requested_by(thread_id) or v.get("filed_by"),
    }


@app.post("/approve/{thread_id}", response_model=CaseResult)
async def approve(thread_id: str, req: ApproveRequest,
                  p: CanDecide) -> CaseResult:
    if ledger.approval_status(thread_id) != "pending":
        raise HTTPException(409, "no pending approval for this case")
    if ledger.requested_by(thread_id) == p.user_id:  # four-eyes, FP-RM-01 §2
        raise HTTPException(403, "you filed this case; a second person must decide it")
    case_id = thread_id.split(":", 1)[0]
    try:
        result = await run_in_threadpool(resume, app.state.graph, thread_id, case_id,
                                         req.decision, p.name, req.note, p.user_id)
    except ledger.SelfApproval as e:  # the ledger's own check, if the one above were bypassed
        raise HTTPException(403, str(e)) from e
    return await _logged(result)


_CONSOLE = REPO_ROOT / "console" / "dist"
if _CONSOLE.exists():
    app.mount("/console", StaticFiles(directory=_CONSOLE, html=True), name="console")


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    """The bare URL opens the reviewer console (or the API docs where it isn't built)."""
    return RedirectResponse("/console/" if _CONSOLE.exists() else "/docs")
