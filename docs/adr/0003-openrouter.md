# ADR 0003 · OpenRouter for model access

**Status:** accepted (Week 1) · **Deciders:** FDE, the project owner

## Context
Each node should be able to use a different model, the triage node must later point at a self-hosted distilled model, and Finance needs an exact cost per case.

## Decision
All frontier model calls go through **OpenRouter** via its OpenAI-compatible API (`langchain-openai` `ChatOpenAI` with `base_url`). The model per node lives in `config/models.yaml`. Requests set `usage: {include: true}` so each response carries its exact cost. The distilled model is served by vLLM, which also speaks the OpenAI API.

Defaults at Week 1 were `anthropic/claude-sonnet-5.5` everywhere except signal-miner extraction (`anthropic/claude-haiku-5.5`). **Superseded in Week 3 by [ADR 0010](0010-cost-routing.md):** Haiku 5.5 for triage, investigate, decide and judges; Sonnet 5.5 for respond.

## Alternatives
- **Direct provider SDKs:** one client per provider, and switching providers changes code.
- **A self-hosted gateway:** more to operate, for no gain at this scale.

## Consequences
Swapping any node's model, including triage → vLLM, is a config change (tested in `tests/test_llm_config.py`). Prompts and data go to a third-party router: only scrubbed complaint text is sent, and this is recorded in the data card.
