# ADR 0010 · Cost-aware model routing and eval budget

**Status:** accepted (Week 3) · **Deciders:** the project owner, Elena Rossi (fictional, Finance)

## Context
With Sonnet 5.5 on every step, a case cost about $0.056 including judges, and the project about $120–150 in model credits. The owner set a much lower budget, starting with a $20 key limit topped up as needed. Prices on OpenRouter (Dec 2026, per million tokens): Haiku 5.5 $0.10 in / $0.50 out; Sonnet 5.5 $2 in / $10 out.

## Decision
1. **Balanced routing (default, `config/models.yaml`):** Haiku 5.5 for triage, investigate (SQL), decide and the judges; **Sonnet 5.5 only for respond**, the customer-facing reply that carries the groundedness (≥ 0.90) and quality (≥ 4/5) bars. Estimated ~$0.012 per case with judges.
2. **Frontier reference (`config/models.frontier.yaml`):** Sonnet on every agent step, run **once** on the dev slice (`make eval-frontier`, ~$3.50) to anchor the Gate 4 comparison. Judges stay on Haiku so both profiles are scored identically.
3. **Dev slice:** a fixed, stratified 60-case subset of the CI split (12 per product) for Week 4 iteration, run without judges (`make eval-dev`, ~$0.70). The full 240-case CI split with judges runs only at gates.
4. **Prompt size:** at most 20 account rows in the decide, respond and judge prompts (was 40). These rows are the largest part of each prompt.
5. **Spend guard:** `evals.run --max-cost-usd` (default $8, env `EVAL_MAX_COST_USD`) stops starting new cases once measured spend reaches the cap. The result records `stopped_early_on_budget`.

## Estimated budget (to be replaced by measured cost after the first runs)

| Item | Est. |
|---|---|
| Gate 2: smoke + 240 CI + 60 holdout | ~$4 |
| Frontier reference (60, all Sonnet) | ~$3.50 |
| Week 4: ~8 dev iterations + 2 full gated runs | ~$11 |
| CI eval gate, ~10 PRs × (40 scenarios + 40 golden) | ~$10 |
| Week 5: teacher labels + distilled-model evals | ~$7 |
| **Total** | **~$35–45** |

## Consequences
- **Gate 4 cost target restated (CR-003):** with triage already on Haiku, distilling triage alone can't halve the cost per case. The Gate 4 claim becomes cost per case **against the all-frontier reference**, at equal quality on the same set, from routing plus the distilled triage model.
- **Judges on Haiku** are only trusted after calibration against the 50 human grades. If agreement is below the eval-plan threshold, the judge moves to Sonnet for gate runs only.
- **Teacher labels for distillation** come from Haiku triage plus CFPB gold labels. Training on gold labels is the primary signal.
