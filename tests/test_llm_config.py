import pytest

from resolveloop.config import load_models_config
from resolveloop.llm import chat_model_kwargs


def test_repo_config_has_all_nodes():
    cfg = load_models_config()
    for node in ("triage", "investigate", "decide", "respond", "judge", "signal_miner"):
        assert node in cfg.nodes


def test_openrouter_kwargs(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test")
    monkeypatch.delenv("OPENROUTER_BASE_URL", raising=False)
    kw = chat_model_kwargs("triage", load_models_config())
    assert kw["base_url"] == "https://openrouter.ai/api/v1"
    assert kw["extra_body"]["usage"] == {"include": True}
    assert kw["default_headers"]["X-Title"] == "ResolveLoop"


def test_vllm_swap_is_config_only(tmp_path, monkeypatch):
    monkeypatch.setenv("VLLM_BASE_URL", "http://localhost:8001/v1")
    monkeypatch.setenv("VLLM_API_KEY", "x")
    p = tmp_path / "models.yaml"
    p.write_text(
        "providers:\n  vllm: {base_url_env: VLLM_BASE_URL, api_key_env: VLLM_API_KEY}\n"
        "nodes:\n  triage: {provider: vllm, model: ferrow/triage-lora}\n"
    )
    kw = chat_model_kwargs("triage", load_models_config(p))
    assert kw["base_url"] == "http://localhost:8001/v1"
    assert kw["model"] == "ferrow/triage-lora"
    assert "extra_body" not in kw


def test_missing_key_is_clear(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENROUTER_API_KEY"):
        chat_model_kwargs("triage", load_models_config())


def test_unknown_node():
    with pytest.raises(KeyError):
        load_models_config().node("nope")


def test_reasoning_and_max_tokens_reach_openrouter(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test")
    cfg = load_models_config()
    kw = chat_model_kwargs("triage", cfg)
    assert kw["extra_body"]["reasoning"] == {"enabled": False}
    assert kw["max_tokens"] == cfg.nodes["triage"].max_tokens
