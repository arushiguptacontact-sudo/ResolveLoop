# ADR 0009 · One tool contract: in-process for the agent, MCP for everyone else

**Status:** accepted (Week 2) · **Deciders:** FDE

## Context
The scope asked for an MCP server so that the agent and any MCP client (desktop assistants, other agents) call the same SQL-lookup and policy-search contract. The plan suggested the agent itself call the tools through an MCP client adapter.

## Decision
- `src/resolveloop/mcp_server.py` (MCP Python SDK 2.x, `MCPServer`) exposes `lookup_transactions` and `search_policy`, annotated read-only and non-destructive, over stdio or streamable HTTP.
- Both MCP tools are thin wrappers over the **same functions** the agent's `investigate` node calls in-process (`tools/sql_tool.run`, `tools/policy_search.search`). The guarantees (sqlglot validation, RLS, read-only role, timeout) live in those functions, so they hold on both paths.
- The agent does **not** go through an MCP transport per case.

## Why
An MCP hop inside every case adds a subprocess or HTTP round-trip, another failure mode and another span, for no change in behaviour. The contract is what matters, and a test pins it: `tests/test_mcp_server.py` calls the tools through a real MCP client (in-memory transport) and asserts identical results to the in-process calls.

## Consequences
External assistants get the exact tool the agent uses. If a deployment needs the tools in a separate process (for example to isolate database credentials from the agent), the investigate node can switch to an MCP client with no change to the contract.
