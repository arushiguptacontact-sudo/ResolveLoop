"""Send OpenInference spans to Arize AX.

The OpenInference LangChain instrumentor also covers LangGraph, so every node,
tool call and LLM call becomes a span once `setup_tracing()` has run.
"""

from __future__ import annotations

import logging
import os

log = logging.getLogger(__name__)
_INITIALISED = False


def setup_tracing(project_name: str | None = None) -> bool:
    """Register the Arize exporter and instrument LangChain. Returns False if not configured."""
    global _INITIALISED
    if _INITIALISED:
        return True

    space_id = os.getenv("ARIZE_SPACE_ID")
    api_key = os.getenv("ARIZE_API_KEY")
    if not (space_id and api_key):
        log.warning("ARIZE_SPACE_ID / ARIZE_API_KEY not set: tracing disabled.")
        return False

    from arize.otel import register
    from openinference.instrumentation.langchain import LangChainInstrumentor

    tracer_provider = register(
        space_id=space_id,
        api_key=api_key,
        project_name=project_name or os.getenv("ARIZE_PROJECT_NAME", "resolveloop"),
    )
    LangChainInstrumentor().instrument(tracer_provider=tracer_provider)
    _INITIALISED = True
    return True
