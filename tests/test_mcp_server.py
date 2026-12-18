"""MCP contract tests: a real MCP client talks to the server in memory."""

import json
import os

import pytest
from mcp.client import Client

from resolveloop.mcp_server import server
from resolveloop.tools import policy_search, sql_tool

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def _payload(result):
    if getattr(result, "structured_content", None):
        return result.structured_content
    return json.loads(result.content[0].text)


async def test_tools_are_listed_as_read_only():
    async with Client(server) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
    assert set(tools) == {"lookup_transactions", "search_policy"}
    for t in tools.values():
        assert t.annotations.read_only_hint and not t.annotations.destructive_hint
    assert "customer_id" in json.dumps(tools["lookup_transactions"].input_schema)


async def test_unsafe_sql_is_rejected_over_mcp():
    async with Client(server) as client:
        res = await client.call_tool("lookup_transactions",
                                     {"customer_id": "cus-x", "sql": "DELETE FROM accounts"})
    body = _payload(res)
    assert body["ok"] is False and "only SELECT" in body["error"]


def _db_ready():
    try:
        import psycopg

        with psycopg.connect(os.environ.get("DATABASE_URL", ""), connect_timeout=2) as c:
            return c.execute("SELECT count(*) FROM policy_chunks").fetchone()[0] > 0
    except Exception:
        return False


@pytest.mark.skipif(not _db_ready(), reason="seeded local Postgres not available")
async def test_mcp_and_in_process_calls_agree():
    import psycopg

    with psycopg.connect(os.environ["DATABASE_URL"]) as c:
        cid = c.execute("SELECT customer_id FROM cases ORDER BY case_id LIMIT 1").fetchone()[0]
    sql = "SELECT txn_id, amount_eur FROM transactions ORDER BY txn_id"
    async with Client(server) as client:
        via_mcp = _payload(await client.call_tool("lookup_transactions",
                                                  {"customer_id": cid, "sql": sql}))
        pol = _payload(await client.call_tool("search_policy",
                                              {"query": "late payment fee", "k": 3}))
    direct = sql_tool.run(cid, sql)
    assert via_mcp["rows"] == direct.rows and via_mcp["row_count"] > 0
    assert [h["citation"] for h in pol["hits"]] == \
        [h.citation for h in policy_search.search("late payment fee", k=3)]
