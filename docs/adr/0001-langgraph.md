# ADR 0001 · LangGraph for the agent

**Status:** accepted (Week 1) · **Deciders:** FDE

## Context
The agent has five fixed steps, one of which must pause for a human and resume later (refunds over €200). Every step must be traceable and testable on its own, and the triage step must be swappable for a distilled model.

## Decision
Use **LangGraph** with one node per step, a typed `CaseState`, `interrupt()` for the approval pause and a Postgres checkpointer to persist paused cases.

## Alternatives
- **Single ReAct loop:** fewer moving parts, but the order of steps isn't guaranteed, each step can't be evaluated alone, and the pause is ad hoc.
- **Plain Python functions:** fully explicit, but no checkpointing or interrupt/resume without building it.
- **Vendor agent frameworks:** would tie the neutral core to one platform before the ports.

## Consequences
Explicit nodes map one-to-one to trace spans (OpenInference instruments LangGraph) and to per-step metrics. NVIDIA's NeMo Agent Toolkit profiler and Databricks MLflow both have LangGraph integrations, which keeps the ports short.
