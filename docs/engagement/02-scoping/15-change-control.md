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

### CR-002: Bar re-tune after baseline
- **Raised by / date:** FDE, Gate 2 review (Week 3).
- **Context:** the baseline is below the bar on 8 of 12 metrics ([scorecard](../../eval-plan.md#baseline-gate-2-recorded-19-dec-2026)). The worst gaps (escalating almost every case, the SQL step lacking the received date, triage flags over-set) are agent defects with known fixes, not evidence that a threshold is unrealistic. p95 latency (13.2 s against 10 s) is the only candidate for a re-tune.
- **Decision:** **Deferred**, agreed by Ines Varga (fictional). No threshold changes at Gate 2. The one permitted re-tune is held until the Week 4 fixed run, so a threshold is never loosened to fit a defect. The latency threshold is revisited then, with Tom Okafor (handlers) consulted on handler waiting time.
