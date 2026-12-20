# Port note: ResolveLoop on the NVIDIA stack

> One page, not built. It maps ResolveLoop's loop onto NVIDIA's agent and model tooling. Product facts were checked in December 2026 (links below).

**A correction to the original plan.** The scope named the NeMo Agent Toolkit (`nat eval` and its profiler) as the NVIDIA eval layer. The toolkit's own README now says it "has reached end of life" and no longer receives updates. Its migration guide points to three projects: **NeMo Helix** (evaluate, optimise and safety-test agents), **NeMo Relay** (instrument LLM and tool calls, export traces) and **NeMo Fabric** (run agent harnesses through one interface). This note uses those, and building a new engagement on the retired toolkit would be a mistake to flag to the customer.

## Mapping

| ResolveLoop today | On NVIDIA | Notes |
|---|---|---|
| Distilled triage: Llama 3.2 3B + LoRA, served by vLLM (Week 5) | **NIM** for serving, **NeMo Customizer** (LoRA SFT) for training, a **Nemotron** small model as the base | Same OpenAI-compatible endpoint, so a config change in `config/models.yaml`. Nemotron-Mini-4B was the planned second candidate (ADR 0006) |
| Weeks 4–5 loop: traces → failure modes → a cheaper model through the same gate | The **Data Flywheel Blueprint**: curates datasets from agent logs, spins up candidate NIMs (smaller or fine-tuned), runs in-context-learning and LoRA experiments, and surfaces the cheapest model that meets accuracy, latency and cost targets, with NeMo Evaluator | The closest product match to what this repo does by hand. Our Gate 4 is the cautionary case: the flywheel must gate on safety flags, not only on accuracy and cost |
| Arize AX tracing (OpenInference) | **NeMo Relay**: trajectories, traces, logs and metrics | Keep OpenInference/OpenTelemetry spans; change the exporter |
| Eval harness, calibrated judges, CI gate | **NeMo Helix** for agent evaluation and safety testing; **NeMo Evaluator** for model-level metrics (LLM-as-judge, tool-calling accuracy) | The deterministic checks (policy violations, read-only SQL, escalation recall) stay as code; they are what blocked the distilled model |
| Self-check and tipping-off guard on the reply (F-series fixes) | **NeMo Guardrails** output rails | See below |

## Guardrails on the reply

Two of the agent's deterministic reply guards fit output rails: the tipping-off phrase guard for restricted accounts, and the rule against restating amounts the evidence doesn't support. They would be configured as:

```yaml
# config.yml
rails:
  output:
    flows:
      - self check output        # LLM-checked against the Ferrow reply policy (prompts.yml)
      - no tipping off           # Colang flow in rails/output.co: block wording that reveals
                                 # why an account is restricted (FP-AC-03), as the code guard does today
```

The code guards stay in the agent, and the rails are a second layer that runs the same way for any model behind them. That matters if triage or respond moves to a self-hosted model.

## What the Gate 4 result means for an NVIDIA engagement

Our distilled 3B triage matched the frontier model on issue labels but missed a vulnerable customer, and at 3,000 complaints a month it cost more than per-token Haiku ([model card](../model-card.md)). The NVIDIA pitch for self-hosting (NIM, Nemotron, the flywheel) is strongest:
- at high volume, with GPUs kept busy;
- where data must stay on infrastructure the bank controls;
- where a custom taxonomy matters.

The engagement should size those first. The break-even for this workload is about 1,700 triage calls an hour on a T4.

## What would be verified first

1. Helix's evaluation API, and whether our scenario checks can run as custom evaluators inside it.
2. Whether the Data Flywheel Blueprint can enforce a hard gate on our escalation-recall scenarios before it promotes a candidate model.
3. NIM support for a LoRA adapter on the chosen Nemotron base, and its T4/L4 memory footprint.

Sources: [NeMo Agent Toolkit migration guide (end of life, alternatives)](https://github.com/NVIDIA/NeMo-Agent-Toolkit/blob/main/docs/source/resources/migration-guide.md) · [NeMo Helix docs](https://docs.nvidia.com/nemo-helix) · [NeMo Relay](https://github.com/NVIDIA/NeMo-Relay) · [NeMo Fabric](https://github.com/NVIDIA/NeMo-Fabric) · [Data Flywheel Blueprint](https://build.nvidia.com/nvidia/build-an-enterprise-data-flywheel) · [NeMo Guardrails YAML schema](https://docs.nvidia.com/nemo/guardrails/configure-guardrails/yaml-schema)
