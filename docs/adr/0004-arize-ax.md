# ADR 0004 · Arize AX for tracing and online evaluation

**Status:** accepted (Week 1) · **Deciders:** FDE, the project owner

## Context
Every node, tool call and LLM call needs to be visible per case. Failing traces must become scenarios, and live traffic must be sampled and scored with the same judges used offline.

## Decision
Use **Arize AX (hosted)** with **OpenInference** instrumentation (`openinference-instrumentation-langchain`, which covers LangGraph) and `arize-otel` for registration. No self-hosted Phoenix.

## Alternatives
- **Self-hosted Phoenix:** same spans, but another service to run.
- **Platform-native tracing (MLflow, AgentCore):** used in the ports, but not as the neutral core.

## Consequences
Tracing is OpenTelemetry-based, so the same spans can be redirected in the ports. Traces contain complaint text: scrubbed before prompts, retention matched to logs (30 days). Free-tier volume limits are watched in the RAID log.
