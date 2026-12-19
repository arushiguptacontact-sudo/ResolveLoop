# ADR 0006 · Small model and compute for triage distillation

**Status:** accepted (Week 5) · **Deciders:** FDE, Elena Rossi (fictional, cost), project owner

## Context
Week 5 distils the triage step into a small open model, served on one L4 GPU, which must pass the same gate at ≤ 50% of baseline cost per case. Open questions from the scope: which model, and where to fine-tune.

## Decision (proposed)
- **Model:** a small **NVIDIA Nemotron** instruct model (strongest NVIDIA story), with **Llama 3.2 3B Instruct** as the fallback if the Nemotron candidate doesn't fit an L4 with vLLM at acceptable latency. Final choice made on a held-out validation split of the training pool.
- **Fine-tuning compute:** LoRA with Unsloth on a **free notebook GPU** (Colab/Kaggle T4) first; a paid hourly GPU only if training time exceeds the free tier.
- **Serving:** vLLM on Cloud Run with an L4 in europe-west4, min instances 0.

## Consequences
Distilled cost per case = GPU price per hour × wall time ÷ cases, documented in the model card next to the per-token cost of the frontier triage.

## Decision (Week 5, accepted)

The free-notebook route was replaced by GCP when the project owner set up a project. That gives one cloud for training and serving, and GPU cost per case is measured, not estimated.

- **Training:** a Cloud Run **job** on one NVIDIA L4 (`deploy/distill.sh train`), from an image built by Cloud Build (`distill/train/`). It runs a 4-bit LoRA with Unsloth (rank 16, 2 epochs, loss on the assistant JSON only) and merges the adapter to 16-bit for serving. If the project can't run GPU jobs on Cloud Run, the same image runs on a spot Compute Engine `g2-standard-8`.
- **Candidates (bake-off):** `unsloth/Llama-3.2-3B-Instruct` (an ungated mirror of Llama 3.2 3B Instruct) and `nvidia/Nemotron-Mini-4B-Instruct`. The winner is chosen on the validation split of the training set (JSON validity first, then product and issue accuracy, then latency), before it ever sees the golden set.
- **Training data:** 3,300 complaints from the CFPB training pool (660 per product), with no golden overlap (a hard error) and the 80 discovery complaints filtered out. Product and issue come from the CFPB labels; flags, urgency and summary come from the teacher (Haiku 5.5) (`resolveloop.distill.build_dataset`). The narratives are public CFPB text, uploaded only to a private bucket in europe-west4 and never committed.
- **Serving:** vLLM on Cloud Run, one L4, min instances 0, max 1, API key required (`deploy/distill.sh serve`). The agent switches with `config/models.distilled.yaml` and no code change.
- **Cost per case:** instance price per hour × eval wall time ÷ cases, added to token costs. The GPU is billed while idle, so this is conservative. Rates are recorded in the profile and checked against the billing export.
- **Gate 4 comparison:** against the all-frontier reference profile (CR-003), at equal quality on the same gate.

## Outcome (Week 5, Gate 4)

- **Compute changed to Colab.** Google refused every GPU quota request for the new project: Cloud Run L4 jobs and Compute Engine GPUs both have a quota of 0, and the increase was refused for "not enough usage history" (RAID I23). Training and serving moved to a free Colab T4 ([`distill/colab/train_and_serve.ipynb`](../../distill/colab/train_and_serve.ipynb)). The model is the same, and so is the training script ([`distill/train/train.py`](../../distill/train/train.py)). The Cloud Run path (`deploy/distill.sh`, `config/models.distilled.yaml`) is kept for a project that has quota.
- **Cost is priced as if the T4 were rented:** $0.54/h ([`models.distilled-colab.yaml`](../../config/models.distilled-colab.yaml)). Colab was free.
- **Bake-off dropped.** Only Llama 3.2 3B was trained, for 1 epoch (50 min), to fit the Colab session. Nemotron-Mini-4B was not run.
- **Result:** Gate 4 was **not passed** by the distilled model. Product accuracy fell (0.717 → 0.633), escalation recall fell (1.00 → 0.80), and p95 latency rose. Cost was 43% of all-frontier, but 6% above the Balanced profile, because Haiku triage is only 2.3% of a case's cost. Balanced stays in production. See the [model card](../model-card.md) and the [Gate 4 review](../engagement/04-optimization/40-gate4-review.md).
