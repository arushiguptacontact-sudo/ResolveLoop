# 15 · Change control

> Fictional engagement. How Ferrow Bank (fictional) asks for changes to scope, deliverables, acceptance criteria or the eval bar.

## Process

1. Anyone raises a change request (CR) using the template below.
2. The FDE assesses impact on deliverables, timeline, the bar and risk, within 2 business days.
3. The sponsor decides. Compliance must agree to any change to a compliance metric. **Policy violations (0) and SQL read-only (100%) are not changeable.**
4. The decision is recorded here and in the RAID log, and announced in the Friday status.

## Template

```markdown
### CR-NNN: <title>
- Raised by / date:
- Change requested:
- Reason:
- Impact (deliverables, timeline, bar, risk, cost):
- Options:
- Decision (approve / defer / reject), by whom, date:
```

## Log

### CR-001: Multilingual complaints
- **Raised by / date:** Tom Okafor, Week 1, Day 3 (scoping workshop)
- **Change requested:** handle complaints in Dutch and German as well as English.
- **Reason:** a share of Ferrow's customers write in their own language.
- **Impact:** needs a multilingual golden set with gold labels (none available from the stand-in data), new judge calibration, likely 2+ weeks. It would push Gate 4 past Week 6.
- **Decision:** **Deferred** to post-engagement next steps (closeout memo). Decided by Ines Varga, Week 1, Day 3.

### CR-003: Cost-aware model routing and a restated Gate 4 cost target
- **Raised by / date:** Elena Rossi (Finance), Week 3, after the first cost estimate (~$0.056 per case, about $120–150 of model credits for the engagement).
- **Change requested:** cut model spend substantially without moving any quality or safety bar.
- **Impact:**
  - Cheap model (Haiku 5.5) for triage, SQL, decide and judges; frontier model (Sonnet 5.5) only for the customer reply.
  - Iterate on a fixed 60-case dev slice; full golden runs at gates only.
  - Estimated ~$35–45 in total ([ADR 0010](../../adr/0010-cost-routing.md)).
  - Because triage is already cheap, distilling it alone can't halve cost per case, so the Gate 4 cost target is restated: **≤ 50% of an all-frontier reference run at equal quality**, not 50% of the Gate 2 baseline.
  - No other metric changes. Judges on the cheap model are trusted only after calibration.
- **Decision:** **Approved** by Ines Varga, with Elena Rossi consulted, Week 3. Recorded in [`bar.yaml`](../../../evals/bar.yaml) and the [success criteria](13-success-criteria.md).
- **Outcome (Week 5, Gate 4):** the Balanced profile meets the restated target at **40% of the all-frontier cost per case**. The distilled triage model reached 43% but failed the gate on quality, and costs 6% more than Balanced ([Gate 4 review](../04-optimization/40-gate4-review.md)).

### CR-002: Bar re-tune after baseline
- **Raised by / date:** FDE, Gate 2 review (Week 3).
- **Context:** the baseline is below the bar on 8 of 12 metrics ([scorecard](../../eval-plan.md#baseline-gate-2-recorded-19-dec-2026)). The worst gaps (escalating almost every case, the SQL step lacking the received date, triage flags over-set) are agent defects with known fixes, not evidence that a threshold is unrealistic. p95 latency (13.2 s against 10 s) is the only candidate for a re-tune.
- **Decision:** **Deferred**, agreed by Ines Varga (fictional). No threshold changes at Gate 2. The one permitted re-tune is held until the Week 4 fixed run, so a threshold is never loosened to fit a defect. The latency threshold is revisited then, with Tom Okafor (handlers) consulted on handler waiting time.

### CR-004: What the CI eval gate blocks on
- **Raised by / date:** FDE, Week 4, Day 1 (RAID I12).
- **Change requested:** the CI gate blocks a PR on (a) any hard constraint broken (policy violations > 0, any non-read-only SQL), and (b) any metric that regresses against `main` by more than its tolerance. Tunable metrics below the bar are shown in the PR comment as "below bar (not blocking)" until go-live, when `enforce_bar` is switched on. For rates, the tolerance is the larger of 2 points and one standard error of the difference, given the run sizes.
- **Reason:** the baseline is below the bar on 8 metrics, so the gate as written would fail every PR, good or bad, and teach the team to ignore it. In the 40-case CI slice one case is 2.5 points, larger than the 2-point tolerance, so ordinary model noise would also block.
- **Impact:** the gate keeps blocking what matters (unapproved payments, write SQL, real regressions). The CI slice catches gross regressions (about 8–10 points at n = 40); finer changes are caught by the full 240-case run before each gate. The empirical noise floor is measured by re-running `main` and recorded in the eval plan. No threshold changes.
- **Options:** keep blocking on the bar (rejected: always red); a paired per-case test against `main` (better power; revisit once per-case reference rows are committed).
- **Decision:** **Approved** by Ines Varga, with Priya Raman (Compliance) agreeing that the two hard constraints stay blocking at all times. Week 4. Recorded in [`bar.yaml`](../../../evals/bar.yaml) (`noise_z`, `enforce_bar`).
- **Addendum (Week 4, Day 3):** p95 latency gets a measured noise tolerance of 10%, because identical 60-case dev runs gave p95 between 14.1 and 15.7 s. Under the original 2%, clean PRs would fail at random. The Week 4 fixed run is 7.4% slower than the baseline (the self-check rewrite). That is within the tolerance, so it is reported as a deliberate cost in the [failure-mode report](../../failure-modes.md), not hidden. Cost per case keeps 2% (run-to-run spread 0.4%).

### CR-005: Adjudicate golden product and issue labels that the complaint text cannot support
- **Raised by / date:** FDE, Week 4, Day 1.
- **Change requested:** a one-off label review of golden cases whose text contains no product cue. Two reviewers (Tom Okafor plus the FDE) record a second, adjudicated label beside the CFPB label. Results report both raw and adjudicated accuracy. The CFPB label stays the label of record.
- **Reason:** in the CFPB data the consumer picks the sub-product. Of 47 CI cases labelled savings, 20 mention neither savings nor checking, and 3 say "checking" only. 17 of the 25 savings→current errors are in the no-cue group; when a savings cue exists, triage is right 12 times out of 13. Part of the 0.90 product bar may be unreachable from the text alone.
- **Extended (Week 4, Day 3) to issue labels.** After four prompt iterations, issue accuracy is stuck at 0.42–0.46 on the dev slice, within the noise floor. A read-through of the misses shows the CFPB issue the consumer picked often contradicts the narrative. Examples: "two unauthorized transactions" filed as *Funds not handled or disbursed*, which maps to payment_or_transfer; a frozen account filed as *Deposits and withdrawals*; a credit card opened fraudulently in the customer's name filed as *Other features, terms, or problems*. Tuning the prompt further would fit label noise, so it has stopped.
- **Impact:** about 4 hours of reviewer time for both labels on the 240 CI cases. No change to the bar, the split or the holdout. If adjudicated accuracy is high and raw accuracy stays low, the issue-accuracy bar (0.70 against CFPB labels) becomes a CR-002 re-tune candidate, measured against adjudicated labels. It makes the product-accuracy gap explainable instead of looking like an agent fault.
- **Options:** (a) adjudicate and report both (recommended); (b) drop no-cue cases from the golden set (rejected: shrinks the set and hides real ambiguity); (c) leave as is and say so in the eval plan.
- **Decision:** **Pending**, for the sponsor at the Week 4 failure-mode review.
