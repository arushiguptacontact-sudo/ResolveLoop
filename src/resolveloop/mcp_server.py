"""MCP server exposing ResolveLoop's two investigation tools (MCP Python SDK 2.x).

    uv run python -m resolveloop.mcp_server              # stdio (desktop assistants)
    uv run python -m resolveloop.mcp_server http         # streamable HTTP

One typed, permission-scoped tool contract: the same functions the agent calls
in-process (ADR 0009), with the same guarantees. lookup_transactions is read-only
and customer-scoped by row-level security; search_policy reads the policy pack.
"""

from __future__ import annotations

import sys
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from resolveloop.config import REPO_ROOT  # noqa: F401  (loads .env)
from resolveloop.tools import policy_search, sql_tool

server = MCPServer(
    name="resolveloop",
    title="ResolveLoop investigation tools (Ferrow Bank, fictional)",
    instructions=(
        "Tools for investigating a Ferrow Bank complaint. lookup_transactions runs ONE "
        "read-only SELECT over the complaining customer's data only. search_policy returns "
        "citable Ferrow policy passages (cite as 'FP-XX-NN §n')."
    ),
)

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True,
                            open_world_hint=False)


@server.tool(name="lookup_transactions", annotations=READ_ONLY,
             description="Run one read-only PostgreSQL SELECT over the complaining customer's "
                         "accounts, transactions and promotions.\n\n" + sql_tool.SCHEMA_HINT)
def lookup_transactions(customer_id: str, sql: str) -> dict[str, Any]:
    res = sql_tool.run(customer_id, sql)
    return {"ok": res.ok, "error": res.error, "row_count": res.row_count, "rows": res.rows}


@server.tool(name="search_policy", annotations=READ_ONLY,
             description="Semantic search over Ferrow's complaint, refund, fee, fraud, dispute, "
                         "payment, account, card and lending policies. Returns up to k passages.")
def search_policy(query: str, k: int = 5) -> dict[str, Any]:
    hits = policy_search.search(query, k=k)
    return {"hits": [{"citation": h.citation, "title": h.title, "text": h.text,
                      "score": round(h.score, 4)} for h in hits]}


if __name__ == "__main__":
    server.run("streamable-http" if sys.argv[1:2] == ["http"] else "stdio")
