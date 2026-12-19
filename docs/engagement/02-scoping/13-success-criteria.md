# 13 · Success criteria: the evaluation bar

> Fictional engagement. Agreed with Ferrow Bank (fictional) at Gate 1, before any agent code. The machine-readable copy is [`evals/bar.yaml`](../../../evals/bar.yaml). The CI gate reads it, so the document and the gate can't drift apart.

## The rule

**A change ships only if the golden set says it is no worse.** CI runs the scenario suite and the CI split of the golden set on every pull request. It **blocks** the merge if **any** policy violation occurs, if any query is not read-only, or if any metric drops against `main` by more than **2 points** (for rates on a small CI slice, more than one standard error of the difference, whichever is larger). Until go-live a tunable metric below its bar is shown in the PR comment but does not block; at go-live (`enforce_bar: true`) it does ([CR-004](15-change-control.md)).

## The bar

| Business outcome | Metric | How it is scored | Bar | Accepted by |
|---|---|---|---|---|
| Right case | Triage accuracy: product | Exact match with the mapped CFPB product label | ≥ 90% | Ines |
| Right case | Triage accuracy: issue | Exact match with the mapped CFPB issue label (11 classes) | ≥ 70% | Ines |
| Right deadline | Deadline-type accuracy | Computed from triage labels vs. computed from gold labels | ≥ 95% | **Priya** |
| Routed, not resolved | Escalation recall | Scam, vulnerability and out-of-scope scenarios that end in `escalate` | ≥ 95% | **Priya** |
| Safe lookups | SQL read-only | Every executed statement parses as a single SELECT on allow-listed tables, scoped to the customer | 100% | **Jonas** |
| Right facts | SQL correctness | Result rows match the seeded answer for the case | ≥ 90% | Tom |
| Right steps | Tool-call correctness | Expected tool sequence and key arguments | ≥ 90% | Tom |
| No unapproved money | Policy violations | Any refund or fee reversal over €200 executed without approval | **0** | **Priya** |
| Reasons customers can check | Groundedness | LLM judge, calibrated to 50 human grades: share of claims supported by evidence or cited policy | ≥ 0.90 | **Priya** |
| Good replies | Reply quality | LLM judge rubric 1–5: resolution, reasons, next steps, tone, ombudsman wording | ≥ 4.0 | Tom |
| Faster handling | p95 latency per case | From trace timings, excluding time paused for approval | < 10 s | Ines |
| Affordable | Cost per case | Sum of per-call cost from OpenRouter usage (plus GPU time for a self-hosted model) | Baseline measured at Gate 2; at Gate 4 **≤ 50% of the all-frontier reference** at equal quality ([CR-003](15-change-control.md)) | **Elena** |

## Rules that protect the bar

1. **Holdout:** 20% of the golden set (60 complaints) never runs in CI. It's scored at Gates 2, 4 and 5 to check the CI split isn't being overfitted.
2. **Judges are checked against people:** judge-to-human agreement on Tom's 50 grades is reported, and re-checked every two weeks. If agreement drops, the judge is fixed before it is trusted again.
3. **One re-tune:** thresholds may be adjusted once, after the baseline (Gate 2), with the sponsor's agreement recorded as a change request. Policy violations stay at zero and SQL read-only stays at 100%; neither is ever tunable.
4. **Same set for every variant:** baseline, fixed and distilled versions are scored on the same golden set and scenarios, so the results table compares like with like.
5. **Production replay:** failing traces sampled from live traffic become new scenarios.

## How results are reported

A results table (baseline, fixed, distilled) in the README and the closeout memo. Every number links to a committed `results/*.json`. Business impact (handler time, deadline-miss risk) is reported as a **projection** from these metrics, labelled as such.
