"""Day-1 smoke test: one traced LLM call per configured provider.

    uv run python -m resolveloop.smoke [node]

Confirms the OpenRouter key works and that a span lands in Arize AX.
"""

from __future__ import annotations

import sys

from resolveloop.llm import get_chat_model
from resolveloop.tracing import setup_tracing


def main(node: str = "triage") -> None:
    traced = setup_tracing()
    llm = get_chat_model(node)
    reply = llm.invoke("Reply with exactly: ResolveLoop smoke test OK")
    usage = reply.response_metadata.get("token_usage", {})
    print(f"node={node} model={llm.model_name}")
    print(f"reply={reply.content!r}")
    print(f"usage={usage}")
    print(f"tracing={'on (check Arize AX)' if traced else 'off (Arize keys not set)'}")
    if traced:
        from opentelemetry import trace

        trace.get_tracer_provider().force_flush()


if __name__ == "__main__":
    main(*sys.argv[1:2])
