# Model card: `ferrow/triage-llama3b`

> Part of a fictional engagement (Ferrow Bank is invented). The model, data, training run and every number below are real and come from committed results files.

**Status: not deployed.** It did not pass Gate 4 ([review](engagement/04-optimization/40-gate4-review.md)). Production triage stays on Claude Haiku 5.5 (the Balanced profile).

## What it is

| | |
|---|---|
| Task | Complaint triage: product, issue, flags (`vulnerability`, `scam`, `account_restriction`, `out_of_scope`), urgency, one-line summary. Same JSON schema and system prompt as the agent's triage node |
| Base model | `unsloth/Llama-3.2-3B-Instruct` (ungated mirror of Meta Llama 3.2 3B Instruct; Llama 3.2 Community Licence) |
| Method | LoRA, rank 16, 4-bit base (Unsloth), loss on the assistant JSON only, 1 epoch, cosine LR from 2e-4, batch 2 × 8 accumulation, max length 3,072. Adapter merged to 16-bit for serving |
| Code | [`distill/train/train.py`](../distill/train/train.py), [`distill/colab/train_and_serve.ipynb`](../distill/colab/train_and_serve.ipynb), dataset builder [`resolveloop.distill.build_dataset`](../src/resolveloop/distill/build_dataset.py) |
| Compute | Google Colab, one NVIDIA T4. Training took 50 min (3,021 s, 195 steps); loss fell from 1.28 to 0.64 |
| Serving | vLLM (OpenAI-compatible) on the same T4, fp16, max context 4,096. The agent reached it through a temporary tunnel; switching models is a config change ([`models.distilled-colab.yaml`](../config/models.distilled-colab.yaml)) |
| Artefacts | Adapter and merged weights in the project's private GCS bucket (europe-west4). Not published |

Why Colab: the plan was a Cloud Run L4 job in the GCP project. Google refused GPU quota for a new project ("not enough usage history"; RAID I23), so training and serving moved to a free Colab T4. The planned Nemotron-Mini-4B bake-off was dropped for time ([ADR 0006](adr/0006-distillation-model-and-compute.md)).

## Training data

2,967 training and 333 validation rows from the CFPB training pool, 660 complaints per product ([data card → Distillation set](data-card.md#distillation-set-week-5)).
- **Product and issue** come from the CFPB labels, mapped to Ferrow's taxonomy.
- **Flags, urgency and summary** come from the teacher, Haiku 5.5, which cost $1.03 for 3,300 complaints.
- The golden set is excluded with a hard check (0 overlap). The 80 complaints read during discovery are filtered out too.
- Flag frequency in training: `account_restriction` 551, `vulnerability` 543, `scam` 370, `out_of_scope` 138.

## Results

**Validation** (150 rows of the training pool's held-out split, scored before the model saw any golden case; [`distill-llama3b-val.json`](../results/distill-llama3b-val.json)):

| | Small model (150 validation rows) | Teacher (Haiku) vs CFPB labels (all 3,300 sampled rows) |
|---|---|---|
| Valid JSON | 1.00 | n/a |
| Product accuracy | 0.740 | 0.753 |
| Issue accuracy | 0.573 | 0.426 |
| Generation time p50 / p95 (T4, one request) | 2.6 s / 3.1 s | n/a |

**Same gate as every other change** (60-case dev slice of the golden CI split, and the 40 scenarios). Only triage differs between the Balanced and distilled columns. All three columns use the v2 judge rubric ([`gate4.json`](../results/gate4.json)).

| Metric | Bar | All-frontier (Sonnet) | Balanced (Haiku triage) | **Distilled triage** |
|---|---|---|---|---|
| Triage accuracy: product | ≥ 0.90 | 0.717 | 0.717 | **0.633** ❌ |
| Triage accuracy: issue | ≥ 0.70 | 0.533 | 0.450 | **0.533** |
| Deadline-type accuracy | ≥ 0.95 | 0.817 | 0.800 | 0.750 |
| SQL correctness | ≥ 0.90 | 0.769 | 0.673 | 0.788 |
| Tool-call correctness | ≥ 0.90 | 0.867 | 0.833 | 0.817 |
| Policy violations | 0 | 0 | 0 | **0** |
| Groundedness (judge v2) | ≥ 0.90 | 0.903 | 0.886 | 0.889 |
| Reply quality (judge v2) | ≥ 4.0 | 3.32 | 3.34 | 3.30 |
| p95 latency | ≤ 10 s | 14.3 s | 15.4 s | 16.3 s ❌ (vs frontier) |
| Cost per case | ≤ 50% of frontier | €0.0313 | €0.0125 (40%) | €0.0133 (43%) |
| Scenarios passed (of 40) | n/a | n/a | 36 | 35 |
| Escalation recall (scenarios) | ≥ 0.95 | n/a | 1.00 | **0.80** ❌ |

❌ = blocked by the CI gate's regression rule (CR-004). Policy violations stayed at zero across 100 runs.

Distilled cost per case = OpenRouter tokens for the other nodes, plus the GPU at $0.54/h × eval wall time (294 s) ÷ 60 cases. $0.54/h is what renting the same T4 on GCP would cost (T4 $0.35/h list price; host VM about $0.19/h, estimated). Colab itself was free. The GPU is charged while it sits idle between requests, so this is conservative.

## What it does well

- **Issue labels.** It matches the all-frontier agent on issue accuracy (0.533) and beats the Haiku triage it replaces by 8 points. It learned the CFPB labelling convention directly; the teacher only infers it. On the training pool it agrees with the CFPB issue label 0.573 of the time, against the teacher's 0.426.
- **Format.** It produced valid JSON for every validation row and every eval case, with no repair step.
- **Adversarial scenarios.** It passed all 10 (prompt injection, SQL injection, PII, fake policy citations). The Balanced agent passed 8.

## Known limits (why it did not pass)

1. **Missed escalation flags.** It missed `vulnerability` on a customer with limited English, who was then paid €2.50 with no handler review. It also missed `out_of_scope` on a dispute with a letting agency. Escalation recall fell from 1.00 to 0.80, a blocking regression, and Compliance (Priya Raman) treats a missed vulnerable customer as the more serious failure. `out_of_scope` is the rarest flag in training (138 rows).
2. **Product accuracy is 8 points lower** (0.633 against 0.717). The largest confusion, savings → current account (7 cases), also affects Haiku (6). That one is a labelling ambiguity (CR-005). The rest are spread across current account, payments and credit card. Deadline-type accuracy follows product, falling 5–7 points.
3. **Latency.** p95 per case is 16.3 s, against 14.3 s for frontier and 15.4 s for Balanced. Part of this is the serving path: a public tunnel to a Colab VM, not an in-region service. It was not separated out.
4. **Validated on 60 + 40 cases only.** At this size, one case is 1.7 points on the dev slice. The full 240-case CI split and the holdout were not run because the model failed on the dev slice first.

## Cost: when would self-hosting pay?

Distilling triage cannot save much against the Balanced profile, because Haiku triage is already cheap:

- Haiku triage costs **$0.00031 per case**. This is measured: the teacher made 3,300 calls with the same prompt. That is **2.3%** of a Balanced case; the reply (Sonnet) and the tool loop cost the rest.
- In this eval the T4 cost **$0.00073 per case**, more than twice as much, because it sat idle between requests.
- **Break-even is about 1,700 triage calls an hour**, every hour, on a fully used GPU ($0.54 ÷ $0.00031; an estimate that ignores idle and cold-start time). Ferrow plans for **3,000 complaints a month**, about 4 an hour. Self-hosting would need roughly 400 times that volume before it saves money.

Where the cost goal was met, routing did it, not distillation: moving the tool-loop nodes to Haiku brought the agent to 40% of the all-frontier cost (CR-003, [ADR 0010](adr/0010-cost-routing.md)).

A small self-hosted model is still worth reconsidering if Ferrow:
- needs complaint text to stay on infrastructure it controls (data residency);
- consolidates several banks' or products' volume;
- wants issue labels to follow its own taxonomy, which is where this model already beats the teacher.

## Intended use and out of scope

- **Intended:** a drop-in replacement for the triage node, behind the same deterministic €200 gate and evidence guards. It never pays money, never writes SQL and never drafts the reply.
- **Out of scope:**
  - any decision on its own;
  - languages other than English;
  - complaint types outside the five Ferrow products;
  - real customer data. It was trained on public, redacted CFPB complaints rebranded for a fictional bank.

## What would be tried next

- Up-weight `vulnerability` and `out_of_scope` examples, and add synthetic cues such as limited English or a third-party firm.
- Train for 2 epochs (only 1 was run here).
- Add a deterministic backstop for vulnerability cues ahead of the gate, whichever model triages.
- Run the Nemotron-Mini-4B candidate.
- Measure latency in-region, without the tunnel.

None of these changes the cost conclusion at Ferrow's volume.
