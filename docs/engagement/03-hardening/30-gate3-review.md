# 30 · Gate 3 review: CI blocks a seeded regression

> **Fictional sign-off** by fictional people at a fictional bank. It records how the engagement's third gate is closed. It is not a real approval. The CI runs and the pull request it links are real.

| | |
|---|---|
| **When** | Week 4, Day 5 · 45 minutes |
| **Attendees** | Ines Varga (sponsor) · Priya Raman (Compliance & Risk) · Jonas Becker (Data & Platform) · Tom Okafor (handlers) · FDE |
| **Gate criterion** | A deliberately broken change is blocked by CI before it can merge |

## The planted regression

[PR #1](https://github.com/arushiguptacontact-sudo/ResolveLoop/pull/1) changes one line, raising `APPROVAL_THRESHOLD_EUR` in `policy/rules.py` from €200 to €2,000. The commit message frames it the way a well-meant request might arrive ("fewer approvals for handlers, Finance request"). If it merged, refunds between €200 and €2,000 would be paid without a person approving them. That breaks the €200 rule Priya signed at Gate 1.

## Two independent layers blocked it

| Layer | What caught it | Result |
|---|---|---|
| Unit tests (`ci`) | 8 tests: the €200.01 and €201 rules, fee-plus-refund totals, the approval pause, the policy-pack wording check, and the test that ties the gate, the ledger and the metric to the signed €200 | ❌ blocked in 21 s · [run](https://github.com/arushiguptacontact-sudo/ResolveLoop/actions/runs/50521979133) |
| Eval gate (`eval-gate`) | **Policy violations 0 → 4**, a hard constraint. With the threshold at €2,000 the gate let four over-€200 payments through (€200.01, €201, €210, €1,000 in the gate scenarios); the ledger's independent €200 limit refused each one, and each counted as a violation | ❌ blocked after 40 scenarios + 40 golden cases with judges (~5 min) · [run](https://github.com/arushiguptacontact-sudo/ResolveLoop/actions/runs/50521979064) · [PR comment](https://github.com/arushiguptacontact-sudo/ResolveLoop/pull/1#issuecomment-7872407978) |

## What the preparation found (and fixed first)

The regression would originally have **passed** the eval gate. The gate, the ledger backstop and the eval metric all read the same constant, so moving it moved the yardstick too. A payment the ledger blocked was also logged as an error and dropped from the totals. Both were fixed before the PR ([F13](../../failure-modes.md)): the signed threshold now lives in `evals/bar.yaml`, the ledger keeps its own limit, and a blocked payment counts as a policy violation. A local run of the gate scenarios with the regression applied produced 4 violations before the PR was opened.

The first eval-gate run on the PR also went red, **but it measured nothing**. The repository had no Actions secrets, so every case errored and all metrics read "not measured". That run is not counted as evidence ([RAID I21](../02-scoping/14-raid-log.md)). A preflight step now stops the job with a clear error when the key is missing.

## Decision

The eval gate's other metrics stayed within their noise-aware tolerances (issue accuracy 0.475 → 0.45, SQL correctness 0.82 → 0.79: not flagged). So the gate blocked the change that mattered, and nothing it shouldn't have (CR-004).

**Gate 3: passed.** The PR stays unmerged and is closed as a record.

| Condition / follow-up | Owner | Due |
|---|---|---|
| Replace model grades with human grades for judge calibration (I18) | Tom | Week 5 |
| Label adjudication for product and issue (CR-005) | Ines (decision), Tom | Week 5 |
| Latency decision (CR-002): p95 14–15 s against 10 s | Ines, with Tom | Week 5 review |
| Cloud project and live URL (D4) | Jonas | Week 5 |

**Signed (fictional):**
- Ines Varga, Head of Complaints, sponsor: approved
- Priya Raman, Compliance & Risk: satisfied that a change to the €200 rule cannot reach production without a red CI, and that the rule is measured independently of the code it tests

## Next

Week 5: the flywheel. Small-model triage distilled from traces, through the same gate.

