"""Chat model factory: one OpenAI-compatible client per node.

OpenRouter and vLLM both speak the OpenAI chat API, so every node gets a
ChatOpenAI pointed at the base URL its config names. Swapping triage to the
distilled model in week 5 is a change to config/models.yaml only.
"""

from __future__ import annotations

from typing import Any

from langchain_openai import ChatOpenAI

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
    if node_cfg.provider == "openrouter":
        kwargs["default_headers"] = OPENROUTER_HEADERS
        # Ask OpenRouter to return exact cost in the usage block (cost-per-case metric).
        kwargs["extra_body"] = {"usage": {"include": True}}
    return kwargs


def get_chat_model(node: str, cfg: ModelsConfig | None = None) -> ChatOpenAI:
    return ChatOpenAI(**chat_model_kwargs(node, cfg))
