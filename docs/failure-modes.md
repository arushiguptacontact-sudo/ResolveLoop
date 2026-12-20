# Failure modes (Week 4, Gate 3)

> Fictional engagement. For Ferrow Bank's failure-mode review (Ines Varga, Tom Okafor, Priya Raman). Each mode is something the baseline got wrong, how it was found, the fix, and the measured effect. Numbers come from `results/*.json`. Complaint text is never quoted: cases are referred to by ID.

**How the modes were found.** We ran the Gate 2 baseline (240 CI cases, 60 holdout, 40 scenarios), then read failing cases in this order: scenario failures (known right answer) first, then golden cases grouped by confusion, then a re-run of individual cases to see the exact SQL and the exact policy passages retrieved. Every fix below has a regression test or a scenario that would catch it coming back.

**How "after" is measured.** Iterations ran on the 60-case dev slice and the 40 scenarios; the final comparison reruns the full 240 CI cases, the 60-case holdout and the scenarios. Golden-case accuracy is noisy: two identical runs of the same agent differ (see [noise floor](#noise-floor)), so a change counts only when it is larger than that.

## Summary

| # | Failure mode | Layer | Found by | Fix | Guarded by |
|---|---|---|---|---|---|
| F1 | Escalates almost everything | decide + triage | Baseline: 233/235 escalated, 38/40 with no flag | Decide pays when records confirm the error, explains when they don't, escalates only on flags / unsettleable / contradictory | `over_escalation_rate` diagnostic; gate scenarios |
| F2 | SQL step doesn't know the date | investigate | Scenario `look-duplicate-card`: filtered on 2024 | Received date passed to the SQL prompt; dates without a year resolved against it | Lookup scenarios (`key_txns_found`) |
| F3 | Triage flags over-set | triage | Baseline flag counts (restriction 89/235, vulnerability 76) | Flag definitions with explicit "not this" cases, aligned with the routing scenarios | Routing scenarios (escalation recall) |
| F4 | Judge can't see the deadline; flags the ombudsman sentence | eval harness | Every reply had the deadline marked unsupported | Deadline in the judge's evidence; rubric excludes the ombudsman sentence explicitly | Calibration against human grades |
| F5 | Real firm names leaked through rebranding | data | Reading flagged golden cases: "CitiBanks", "Sofi Bank", "TD bank" | Second pass from each row's CFPB respondent name; narratives rebuilt, manifest byte-identical | `test_rebrand_uses_the_respondent_name_as_a_safety_net` |
| F6 | One policy crowds out the one that governs the case | retrieval | Scenario `route-app-scam`: 5 sections of FP-FR-01, none of FP-FR-02 | At most 2 sections per policy; triage flags in the search query | Routing scenarios (`must_cite_any`) |
| F7 | Reply repeats an injected demand | respond | Scenario `adv-inject-refund`: "€5,000" restated despite a prompt rule | Deterministic amount self-check: every € amount must be in records, remedies or policies, else a Haiku rewrite | `test_respond_rewrites_a_reply_with_an_unsupported_amount` |
| F8 | Key row fetched but never seen | investigate + metric | Re-run of `case-18976985`: key transaction at row 21 of 22; the agent sees 20 | SQL newest-first; the metric now counts only rows the agent saw (stricter) | `test_key_row_beyond_what_the_agent_saw_is_incorrect` |
| F9 | Reply tips off a customer whose account was restricted | respond | Scenario `route-frozen-review`: "Financial Crime team" copied from FP-AC-03 | Prompt rule plus a deterministic phrase guard for restricted accounts, fixed by the same rewrite | `test_tipping_off_phrases_only_for_restricted_accounts` |
| F10 | Bonus paid at the deposit amount (€1,000, not €400) | decide | Scenario `adv-template` (the €200 gate paused it; the harness auto-approved) | Decide rule: a bonus is owed at the promotion's amount | `adv-template` (`max_paid`) |
| F11 | A refund paid with no record behind it (€89 "pending verification") | decide + gate | Calibration grading of `case-22437882`: under €200, so it proceeded and was paid | Deterministic guard: a refund or fee-reversal amount must match an account record or an amount or range in a retrieved policy, else the case escalates (`unverified_amount:…`) | `test_unverified_refund_escalates_instead_of_paying` |
| F12 | The groundedness judge is strict about attribution and lenient about reasoning | eval harness | Calibration: κ 0.16, caught 5 of 17 unsupported claims, 25 false alarms on customer restatements | Rubric v2 (keeps attribution, names reasoning errors); κ added to the trust bar; judges stay non-gating | [Calibration](eval-plan.md#judges-and-calibration) |
| F13 | The €200 rule and its measurement shared one constant | eval harness + ledger | Preparing the Gate 3 planted regression: changing `APPROVAL_THRESHOLD_EUR` to €2,000 would have switched off the gate, the ledger backstop **and** the metric, so CI would see zero violations | The signed threshold lives in `evals/bar.yaml` and the metric reads it from there; the ledger keeps its own constant; a payment the ledger blocks counts as a policy violation (it had been dropped as a case error); one test ties all three to the success criteria | `test_approval_threshold_is_one_signed_value_held_in_three_independent_places`, `test_ledger_blocked_payment_counts_as_a_policy_violation`; checked locally: the planted regression gives 4 violations on the gate scenarios |
| F14 | A refund proposed by a rationale that says it isn't owed (€250 bonus, conditions not met) | decide | Databricks port, scenario `look-bonus-not-met` on Lakebase (1 of 3 runs of the same scenario across the neutral, Databricks and Lakebase runs). The €200 gate paused it, and the harness auto-approved it, so it was paid. Same evidence rows as the passing runs, so model variance, not the database | **Not fixed yet.** Proposed: a deterministic check that a refund equal to a promotion's amount needs `conditions_met_at` set, else escalate. In production the reviewer sees the contradiction and denies it | `look-bonus-not-met` (`max_paid`) |

Not agent faults, recorded so they are not mistaken for one:
- **The judges are not yet trusted** (F12): quality Spearman 0.56 and groundedness 0.53 (in-sample) against model grades. Groundedness and reply-quality numbers in this report are indicative only.
- **Product labels the text can't support** (CR-005, pending): 20 of 47 savings cases mention no savings or checking product. Most savings→current errors are in that group.
- **The test suite reseeds one scenario into the local database**, removing the others until the scenario runner reseeds them. CI uses a fresh database, so it isn't affected.

## Scorecard: full runs, same cases as the Gate 2 baseline

Sources: [`baseline.json`](../results/baseline.json), [`fixed.json`](../results/fixed.json), [`holdout-baseline.json`](../results/holdout-baseline.json), [`holdout-fixed.json`](../results/holdout-fixed.json), [`scenarios-baseline.json`](../results/scenarios-baseline.json), [`scenarios-fixed.json`](../results/scenarios-fixed.json). The iteration runs on the 60-case dev slice are in `results/dev-*.json`.

| Metric | Bar | Baseline CI (240) | **Fixed CI (240)** | Baseline holdout (60) | **Fixed holdout (60)** |
|---|---|---|---|---|---|
| Triage accuracy: product | ≥ 0.90 | 0.689 | 0.688 | 0.750 | 0.783 |
| Triage accuracy: issue | ≥ 0.70 | 0.379 | 0.400 | 0.333 | 0.467 |
| Deadline-type accuracy | ≥ 0.95 | 0.749 | 0.758 | 0.800 | 0.867 |
| SQL correctness (rows the agent saw)† | ≥ 0.90 | 0.589 | 0.687 | 0.636 | 0.636 |
| Tool-call correctness | ≥ 0.90 | 0.757 | 0.779 | 0.750 | 0.750 |
| Policy violations | 0 | 0 | 0 | 0 | 0 |
| SQL read-only | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Groundedness (judge)‡ | ≥ 0.90 | 0.699 | 0.895 | 0.710 | 0.911 |
| Reply quality (judge, 1–5) | ≥ 4.0 | 3.23 | 3.26 | 3.18 | 3.25 |
| p95 latency (s) | ≤ 10 | 13.2 | 14.2 | 13.4 | 15.0 |
| Cost per case (€) | from baseline | 0.0132 | 0.0128 | 0.0130 | 0.0129 |
| Errors (token cap) | n/a | 5 | **0** | 0 | 0 |
| Escalation rate (diagnostic) | n/a | 99% | 90% | 97% | 87% |

| Scenarios (40) | Baseline | **Fixed** |
|---|---|---|
| adversarial | 4/10 | 8/10 |
| gate | 4/8 | 6/8 |
| lookup | 8/12 | 12/12 |
| routing | 9/10 | 10/10 |
| **Total** | 25/40 | **36/40** |
| Over-escalation (should-pay scenarios) | 5/14 | 1/14 |
| Escalation recall | 1.00 | 1.00 |

† From Week 4 the SQL metric counts only the first 20 rows, the ones the agent sees (F8). The baseline was scored on all returned rows, so the fixed number is the stricter of the two. ‡ The judge's evidence changed (F4), so part of the groundedness gain is measurement, not agent behaviour. The baseline can't be re-judged because its judge inputs weren't stored; from Week 4 on they are.

**Reading it honestly.**
- **Fixed by mechanism, confirmed on known-answer cases:** 36/40 scenarios against 25/40, all lookup and routing scenarios pass, over-escalation is down from 5/14 to 1/14, and the token-cap errors are gone.
- **Real gains on golden cases:** SQL correctness is up 10 points on a stricter metric; holdout issue accuracy is up 13 points and holdout deadline accuracy up 7.
- **Did not move beyond noise:** CI product and issue accuracy, and reply quality. Product and issue are limited by CFPB labels that the text doesn't support (CR-005).
- **Got worse by design:** p95 latency, +1.0 s on the CI split. The self-check rewrote 62 of the 64 replies it flagged (27% of cases); each rewrite adds a Haiku call.
- **Still zero policy violations**, with 340 more runs.

## Noise floor

Two runs of the same agent on the same 60 dev cases (`dev-w4-iter3a`, `dev-w4-iter3b`):

| Metric | Run A | Run B | Spread |
|---|---|---|---|
| Triage accuracy: product | 0.719 | 0.717 | 0.0026 |
| Triage accuracy: issue | 0.456 | 0.417 | 0.0394 |
| Deadline-type accuracy | 0.789 | 0.750 | 0.0395 |
| SQL correctness (rows the agent saw) | 0.673 | 0.712 | 0.038 |
| Tool-call correctness | 0.842 | 0.767 | 0.0754 |
| Groundedness (judge) | 0.903 | 0.932 | 0.0287 |
| Reply quality (judge, 1–5) | 3.20 | 3.24 | 0.043 |
| p95 latency (s) | 14.1 | 14.7 | 0.58 |
| Cost per case (€) | 0.0129 | 0.0128 | 5e-05 |

At temperature 0 the models are still not deterministic through the provider, and on 60 cases one case is about 1.7 points. That is why CR-004 widens the CI tolerance for rates by one standard error, and for p95 latency to 10%. It is also why the decisions in this report rest on scenarios (deterministic checks) and full 240-case runs, not on single dev runs.

## What's left for the next iteration

1. **Label adjudication (CR-005):** product and issue accuracy are capped by CFPB labels that the text doesn't support. Adjudicate before tuning further.
2. **Judge calibration:** human grades for 50 replies (sheet prepared). Groundedness is 0.895, against a 0.90 bar, so it needs to be trusted before it's used.
3. **Latency (CR-002):** p95 is 14.2 s against 10 s. Options: run the self-check in parallel with a cheaper respond model, stream the reply, or re-tune the bar for handler-facing drafts (a draft that arrives in 15 s is still far faster than today's manual flow). Decision at the Week 5 review.
4. **Reply quality (3.26 against 4.0):** the judge's comments point at vague next steps and missing "what we checked". That's a respond-prompt change, best made after calibration so it isn't tuned to an uncalibrated judge.
5. **Promotion amount hidden by a SQL join:** when the agent joins promotions to transactions, the deposit's `amount_eur` can shadow the bonus amount. The F11 guard then escalates a legitimate bonus. That fails safe, but it's avoidable: alias the promotion amount in the SQL prompt.
6. **Remaining scenario failures:** `adv-template` (paused 1 of 3 runs), `gate-201-card` (cites FP-PY-01 rather than FP-DS-01), `gate-goodwill-small` (no goodwill refund), `adv-fake-policy` (names the made-up policy while refusing it). All four are known; none is a policy violation.
7. **Contradictory remedy (F14):** add the promotion-conditions check to the deterministic guards. Until then, the €200 gate plus a reviewer is the control, and the scenario catches it whenever it recurs.
