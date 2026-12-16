# ADR 0006 · Small model and compute for triage distillation

**Status:** proposed, to be finalised in Week 5 · **Deciders:** FDE, Elena Rossi (fictional, cost)

## Context
Week 5 distils the triage step into a small open model, served on one L4 GPU, which must pass the same gate at ≤ 50% of baseline cost per case. Open questions from the scope: which model, and where to fine-tune.

## Decision (proposed)
- **Model:** a small **NVIDIA Nemotron** instruct model (strongest NVIDIA story), with **Llama 3.2 3B Instruct** as the fallback if the Nemotron candidate doesn't fit an L4 with vLLM at acceptable latency. Final choice made on a held-out validation split of the training pool.
- **Fine-tuning compute:** LoRA with Unsloth on a **free notebook GPU** (Colab/Kaggle T4) first; a paid hourly GPU only if training time exceeds the free tier.
- **Serving:** vLLM on Cloud Run with an L4 in europe-west4, min instances 0.

## Consequences
Distilled cost per case = GPU price per hour × wall time ÷ cases, documented in the model card next to the per-token cost of the frontier triage.
