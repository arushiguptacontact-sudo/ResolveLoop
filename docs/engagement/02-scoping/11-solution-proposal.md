# 11 · Solution proposal

> Fictional engagement. Prepared for Ines Varga (sponsor), Week 1, Day 4. Plain-language version. The technical design is in [design.md](../../design.md).

## The problem in one line

Handlers spend 26 of 43 minutes per case finding things, and too many replies state a decision without a reason. Payment-services deadlines (15 business days) are at risk.

## Options considered

| | A. Rules and reply templates | B. Retrieval assistant (search + chat) | **C. Gated agent with an evaluation loop (recommended)** |
|---|---|---|---|
| What it is | Keyword routing plus template library | Handler asks questions; assistant searches policy | The agent triages, looks up, retrieves policy, proposes a remedy and drafts. A hard gate controls refunds. Every change is measured. |
| Time saved | Low: still manual lookups | Medium: policy search only | **High: lookup, policy and draft prepared before the handler opens the case** |
| Reasons in replies | Generic | Depends on the handler | **Cited per case and checked for grounding** |
| Refund control | Unchanged | Unchanged | **Enforced in code, outside the model** |
| Proof it works | Hard to measure | Hard to measure | **Agreed bar, golden set, CI blocks regressions** |
| Cost | Lowest | Low | Medium, with a plan to halve it (small triage model) |
| Risk | Low value | Unclear quality | Managed by the gate, the human in the loop and evals |

## Recommendation: option C

```mermaid
flowchart LR
  A[Complaint arrives] --> T[1 Triage<br/>what, how urgent,<br/>which deadline]
  T --> I[2 Investigate<br/>accounts, transactions,<br/>policy passages]
  I --> D[3 Decide<br/>refund, fee reversal,<br/>explain or escalate]
  D --> G{4 Gate<br/>over €200?}
  G -- no --> R[5 Respond<br/>draft with reasons<br/>and citations]
  G -- yes --> H[Approver<br/>approve or deny] --> R
  R --> Handler[Handler reviews<br/>and sends]
```

**What the client sees at each gate:**

| Gate | When | What Ferrow sees | What Ferrow decides |
|---|---|---|---|
| 1 | End of Week 1 | This proposal, the SOW and the success criteria | Sign off scope and bar |
| 2 | End of Week 3 | The full flow working and the **baseline scorecard**, honest numbers | Accept the baseline, re-tune the bar once if needed |
| 3 | End of Week 4 | Failure-mode report; **CI blocking a planted regression**; reviewer console | Trust the gate |
| 4 | End of Week 5 | Quality, latency and cost table: large vs small triage model | Which triage model to run |
| 5 | End of Week 6 | Runbook, closeout memo, demo; platform port notes | Accept handover, choose the next step |

## Why this is safe

- **Draft-only in phase 1.** A handler sends every reply.
- **Money is controlled in code.** The model can propose a refund but cannot pass the €200 gate. "Zero violations" is a CI-blocking metric.
- **Read-only data access.** Queries are checked before they run and scoped to one customer.
- **Escalation by design.** Scams, vulnerable customers and out-of-scope complaints always go to a person.
- **Personal data minimised.** Text is scrubbed before prompts, and narratives are never put in vendor tools or public material.

## Investment and next step

Six weeks of FDE time; model and cloud costs reported per case from Gate 2. Next step: sign the [statement of work](12-statement-of-work.md) and the [success criteria](13-success-criteria.md) at the Gate 1 review.
