"""RBAC (ADR 0012): who may read, file and approve; four-eyes on approvals."""

import os
from decimal import Decimal

import pytest

from resolveloop import ledger, rbac
from resolveloop.agent import nodes
from tests.test_agent import FakeLLM, _a_case_id, _use, db

USERS = (("RBAC Handler", "handler"), ("RBAC Approver A", "approver"),
         ("RBAC Approver B", "approver"), ("RBAC Auditor", "auditor"))


def test_permission_matrix_is_the_agreed_one():
    assert rbac.PERMISSIONS["handler"] == {"case:read", "case:file"}
    assert rbac.PERMISSIONS["approver"] == {"case:read", "case:file", "approval:decide"}
    assert rbac.PERMISSIONS["auditor"] == {"case:read"}
    # break-glass can operate the service but never approve money
    assert "approval:decide" not in rbac.PERMISSIONS["operator"]


def test_keys_are_stored_only_as_hashes():
    assert rbac.key_hash("abc") != "abc" and len(rbac.key_hash("abc")) == 64


@pytest.fixture
def users():
    keys = {role_name: rbac.add_user(name, role)[1] for name, role in USERS
            for role_name in [name.split(" ", 1)[1].lower().replace(" ", "_")]}
    yield keys
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        c.execute("DELETE FROM app_users WHERE user_id LIKE 'rbac-%'")


@db
def test_roles_four_eyes_and_break_glass(monkeypatch, users):
    import psycopg
    from fastapi.testclient import TestClient

    from resolveloop.api.main import app

    _use(monkeypatch, FakeLLM(refund=201.0))
    monkeypatch.setattr(nodes, "unverified_payments", lambda remedies, state: [])
    monkeypatch.setenv("RESOLVELOOP_API_KEY", "breakglass-key")
    k = {name: {"X-API-Key": key} for name, key in users.items()}
    op = {"X-API-Key": "breakglass-key"}
    threads = []
    with TestClient(app) as client:
        # authentication
        assert client.get("/me").status_code == 401
        assert client.get("/me", headers={"X-API-Key": "nope"}).status_code == 401
        me = client.get("/me", headers=k["auditor"]).json()
        assert me["role"] == "auditor" and me["permissions"] == ["case:read"]
        assert client.get("/me", headers=op).json()["role"] == "operator"

        # auditor: read only
        assert client.get("/cases?status=all", headers=k["auditor"]).status_code == 200
        assert client.post("/resolve", headers=k["auditor"],
                           json={"case_id": _a_case_id()}).status_code == 403

        # approver A files a case: A may not decide it, B may
        r = client.post("/resolve", headers=k["approver_a"], json={"case_id": _a_case_id()})
        assert r.status_code == 200 and r.json()["status"] == "needs_approval"
        tid = r.json()["thread_id"]
        threads.append(tid)
        assert client.get(f"/cases/{tid}", headers=k["auditor"]).json()["filed_by"] == \
            "rbac-approver-a"
        own = client.post(f"/approve/{tid}", headers=k["approver_a"], json={"decision": "approved"})
        assert own.status_code == 403 and "second person" in own.json()["detail"]
        for who in ("handler", "auditor"):
            assert client.post(f"/approve/{tid}", headers=k[who],
                               json={"decision": "approved"}).status_code == 403
        assert client.post(f"/approve/{tid}", headers=op,
                           json={"decision": "approved"}).status_code == 403
        ok = client.post(f"/approve/{tid}", headers=k["approver_b"],
                         json={"decision": "denied", "note": "no record of the charge"})
        assert ok.status_code == 200 and ok.json()["gate"]["action"] == "denied"

        # break-glass can file (and its filing can be decided by an approver)
        r2 = client.post("/resolve", headers=op, json={"case_id": _a_case_id()})
        assert r2.status_code == 200
        threads.append(r2.json()["thread_id"])

    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        row = c.execute("SELECT status, approver, approver_id, requested_by FROM approvals "
                        "WHERE thread_id=%s", (tid,)).fetchone()
        assert row == ("denied", "RBAC Approver B", "rbac-approver-b", "rbac-approver-a")
        for t in threads:
            c.execute("DELETE FROM remedies_executed WHERE thread_id=%s", (t,))
            c.execute("DELETE FROM approvals WHERE thread_id=%s", (t,))
            c.execute("DELETE FROM case_runs WHERE thread_id=%s", (t,))


@db
def test_ledger_refuses_self_approval_even_without_the_api():
    import psycopg
    tid = "rbac-ledger-test:0001"
    ledger.request_approval(tid, "rbac-ledger-test", Decimal("250.00"), [], requested_by="u1")
    try:
        with pytest.raises(ledger.SelfApproval):
            ledger.record_decision(tid, "approved", "User One", approver_id="u1")
        assert ledger.approval_status(tid) == "pending"
        ledger.record_decision(tid, "approved", "User Two", approver_id="u2")
        assert ledger.approval_status(tid) == "approved"
        # harness / CLI runs have no filer: unaffected
        ledger.request_approval(tid + "b", "rbac-ledger-test", Decimal("250.00"), [])
        ledger.record_decision(tid + "b", "approved", "scenario-harness")
        assert ledger.approval_status(tid + "b") == "approved"
    finally:
        with psycopg.connect(os.environ["DATABASE_URL"]) as c:
            c.execute("DELETE FROM approvals WHERE thread_id LIKE 'rbac-ledger-test%'")
