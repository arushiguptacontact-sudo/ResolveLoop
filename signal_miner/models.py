"""Shared data shapes for the signal miner."""

from __future__ import annotations

import hashlib
from datetime import date

from pydantic import BaseModel, Field

# Countries the job search targets (ISO 3166-1 alpha-2). Ireland kept to show it is checked.
TARGET_COUNTRIES = {"GB": "UK", "DE": "Germany", "NL": "Netherlands", "IE": "Ireland"}


class Listing(BaseModel):
    """One job listing, normalised across feeds."""

    source: str  # greenhouse | lever | amazon_jobs | nvidia_manual
    company: str  # Databricks | AWS | NVIDIA | Palantir
    external_id: str
    title: str
    location: str
    country: str = Field(description="ISO2 country code, or '??' if unknown")
    url: str
    posted: date | None = None
    description: str = ""  # plain text

    @property
    def key(self) -> str:
        return f"{self.source}:{self.external_id}"

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(f"{self.title}\n{self.description}".encode()).hexdigest()[:16]

    @property
    def in_target_country(self) -> bool:
        return self.country in TARGET_COUNTRIES


class ListingCapabilities(BaseModel):
    """What the LLM extracts from one listing (structured output schema)."""

    role_family: str = Field(
        description="One of: AI FDE, Full-stack FDE, Model customization FDE, "
        "Solutions Architect, Deployment Strategist, Other"
    )
    products: list[str] = Field(
        description="Vendor products/platforms named, e.g. MLflow, Unity Catalog, Bedrock, "
        "AgentCore, SageMaker, NeMo, NIM, TensorRT-LLM. Canonical names, no duplicates."
    )
    skills: list[str] = Field(
        description="Technical skills asked for, as short canonical tags, e.g. RAG, Text2SQL, "
        "multi-agent systems, fine-tuning, LoRA, evaluation, guardrails, CI/CD, Python, SQL, "
        "TypeScript, React, LangChain, LangGraph, DSPy, vLLM, Kubernetes."
    )
    eval_requirements: list[str] = Field(
        description="Concrete evaluation/observability/optimisation duties stated in the "
        "listing (e.g. 'design evals', 'monitoring', 'latency and cost budgets'). Empty if none."
    )
    agentic: bool = Field(description="True if the listing asks for agents/agentic systems.")
    customer_facing_travel: str | None = Field(
        default=None, description="Travel requirement as stated, e.g. 'up to 50%', else null."
    )


class EnrichedListing(BaseModel):
    listing: Listing
    capabilities: ListingCapabilities | None = None


def today_str() -> str:
    return date.today().isoformat()
