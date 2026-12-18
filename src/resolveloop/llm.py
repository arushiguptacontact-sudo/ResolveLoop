"""Chat model factory: one OpenAI-compatible client per node.

OpenRouter and vLLM both speak the OpenAI chat API, so every node gets a
ChatOpenAI pointed at the base URL its config names. Swapping triage to the
distilled model in week 5 is a change to config/models.yaml only.
"""

from __future__ import annotations

from typing import Any

from langchain_openai import ChatOpenAI
from pydantic import BaseModel

from resolveloop.config import ModelsConfig, models_config

# Sent to OpenRouter for app attribution. Generic on purpose: no personal data.
OPENROUTER_HEADERS = {"X-Title": "ResolveLoop"}


def chat_model_kwargs(node: str, cfg: ModelsConfig | None = None) -> dict[str, Any]:
    """Build the ChatOpenAI kwargs for a node (split out so it is testable without network)."""
    cfg = cfg or models_config()
    node_cfg, provider = cfg.node(node)
    kwargs: dict[str, Any] = {
        "model": node_cfg.model,
        "temperature": node_cfg.temperature,
        "base_url": provider.base_url(),
        "api_key": provider.api_key(),
        "max_retries": 3,
        "timeout": 60,
    }
    if node_cfg.max_tokens:
        kwargs["max_tokens"] = node_cfg.max_tokens
    if node_cfg.provider == "openrouter":
        kwargs["default_headers"] = OPENROUTER_HEADERS
        # Ask OpenRouter to return exact cost in the usage block (cost-per-case metric).
        kwargs["extra_body"] = {"usage": {"include": True}}
        if node_cfg.reasoning is not None:
            kwargs["extra_body"]["reasoning"] = node_cfg.reasoning
    return kwargs


def get_chat_model(node: str, cfg: ModelsConfig | None = None) -> ChatOpenAI:
    return ChatOpenAI(**chat_model_kwargs(node, cfg))


class Usage(BaseModel):
    node: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0  # OpenRouter reports cost in USD credits


def _usage(node: str, model: str, raw: Any) -> Usage:
    meta = getattr(raw, "response_metadata", {}) or {}
    tu = meta.get("token_usage") or {}
    um = getattr(raw, "usage_metadata", None) or {}
    return Usage(node=node, model=model,
                 input_tokens=um.get("input_tokens", tu.get("prompt_tokens", 0)) or 0,
                 output_tokens=um.get("output_tokens", tu.get("completion_tokens", 0)) or 0,
                 cost_usd=float(tu.get("cost") or 0.0))


def structured[T: BaseModel](node: str, schema: type[T], messages: list) -> tuple[T, Usage]:
    """Call the node's model with structured output; return the parsed object and usage.

    The single seam every agent node uses, so tests can replace it with a fake.
    """
    llm = get_chat_model(node)
    out = llm.with_structured_output(schema, method="json_schema", include_raw=True).invoke(
        messages)
    if out.get("parsing_error") or out.get("parsed") is None:
        raise ValueError(f"{node}: model output did not match {schema.__name__}: "
                         f"{out.get('parsing_error')}")
    return out["parsed"], _usage(node, llm.model_name, out["raw"])
