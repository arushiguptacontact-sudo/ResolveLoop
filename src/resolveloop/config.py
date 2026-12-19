"""Load per-node model routing from config/models.yaml."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODELS_PATH = REPO_ROOT / "config" / "models.yaml"

load_dotenv(REPO_ROOT / ".env")


class ProviderConfig(BaseModel):
    base_url_env: str
    api_key_env: str
    default_base_url: str | None = None

    def base_url(self) -> str:
        url = os.getenv(self.base_url_env) or self.default_base_url
        if not url:
            raise RuntimeError(f"Set {self.base_url_env} (no default base URL for this provider).")
        return url

    def api_key(self) -> str:
        key = os.getenv(self.api_key_env)
        if not key:
            raise RuntimeError(f"Set {self.api_key_env} in .env.")
        return key


class NodeConfig(BaseModel):
    provider: str
    model: str
    temperature: float = 0.0
    max_tokens: int | None = None
    reasoning: dict | None = None  # OpenRouter unified reasoning param, e.g. {enabled: false}


class GpuCost(BaseModel):
    """Self-hosted serving has no per-token price: cost is instance time (ADR 0006)."""
    usd_per_hour: float
    note: str = ""


class ModelsConfig(BaseModel):
    providers: dict[str, ProviderConfig]
    nodes: dict[str, NodeConfig]
    gpu_cost: GpuCost | None = None

    def node(self, name: str) -> tuple[NodeConfig, ProviderConfig]:
        if name not in self.nodes:
            raise KeyError(f"No model configured for node '{name}'. Known: {sorted(self.nodes)}")
        node = self.nodes[name]
        if node.provider not in self.providers:
            raise KeyError(f"Node '{name}' uses unknown provider '{node.provider}'.")
        return node, self.providers[node.provider]


def load_models_config(path: Path | str | None = None) -> ModelsConfig:
    path = Path(path or os.getenv("RESOLVELOOP_MODELS_CONFIG") or DEFAULT_MODELS_PATH)
    if not path.is_absolute():
        path = REPO_ROOT / path
    with path.open() as f:
        return ModelsConfig.model_validate(yaml.safe_load(f))


@lru_cache(maxsize=1)
def models_config() -> ModelsConfig:
    return load_models_config()
