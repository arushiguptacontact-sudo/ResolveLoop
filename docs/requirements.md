# Requirements

> Engineer-facing companion to the [statement of work](engagement/02-scoping/12-statement-of-work.md). Personas are Ferrow Bank roles (fictional). Each story traces to a SOW deliverable (DL) and is accepted against the [eval bar](engagement/02-scoping/13-success-criteria.md).

## Personas

| Persona | Who | Needs |
|---|---|---|
| Handler | Complaints handler (Tom Okafor's team) | An investigated case and a draft they can check quickly |
| Approver | Senior handler / Compliance | Fast, auditable approve/deny for refunds over €200 |
| Compliance reviewer | Priya Raman | Deadlines right, reasons grounded, no unapproved money, escalations routed |
| Sponsor | Ines Varga | Numbers: quality, deadlines, time, cost |
| Operator | Named at handover (Jonas Becker's team) | Deploy, roll back, monitor, control cost |

## User stories

### Triage (DL4)
- **R1.** As a handler, I see each complaint's product and issue (Ferrow taxonomy) on arrival.
  - *Accept:* product accuracy ≥ 90%, issue accuracy ≥ 70% on the golden CI split.
- **R2.** As compliance, every case has a deadline type and due date computed by code from the triage labels (15 business days for payment-service complaints, otherwise 8 weeks).
  - *Accept:* deadline-type accuracy ≥ 95%.
- **R3.** As compliance, complaints showing scam, vulnerability, out-of-scope or account-restriction signals are flagged and escalated, never resolved by the agent.
  - *Accept:* escalation recall ≥ 95% on the flagged scenarios.

### Investigate (DL4)
- **R4.** As a handler, the case shows the customer's relevant transactions found by a read-only lookup.
  - *Accept:* 100% of statements read-only and customer-scoped; SQL correctness ≥ 90% on seeded cases.
- **R5.** As a handler, the case shows the Ferrow policy passages that apply, with IDs and sections.
  - *Accept:* tool-call correctness ≥ 90% (expected tools and arguments).

### Decide and gate (DL4, DL7)
- **R6.** As a handler, the case proposes one or more remedies: refund (amount), fee reversal (amount), explanation, or escalation, with a rationale.
- **R7.** As an approver, any case whose refund plus fee-reversal total exceeds €200.00 pauses before any write and waits for my approve/deny. €200.00 exactly does not pause.
  - *Accept:* zero policy violations; €201 and €200 scenarios behave as stated.
- **R8.** As an approver, I approve or deny in the reviewer console and the case resumes from where it paused. The decision, approver and time are stored.

### Respond (DL4)
- **R9.** As a handler, I get a draft reply that states the outcome, the reasons with citations (`[FP-XX-NN §n]` or account facts), next steps, and the ombudsman referral wording.
  - *Accept:* groundedness ≥ 0.90; reply quality ≥ 4.0/5.
- **R10.** As compliance, claims that can't be traced to retrieved evidence are removed or flagged before the handler sees the draft (self-check).

### Evaluate and gate (DL5, DL6)
- **R11.** As the sponsor, every metric in the bar is reported for each run, with results committed as JSON.
- **R12.** As the sponsor, a pull request that worsens any metric by more than 2 points, falls below the bar, or causes a policy violation cannot merge.
- **R13.** As compliance, the LLM judges are calibrated against 50 human grades and their agreement is reported.

### Operate (DL4, DL10)
- **R14.** As the operator, the API exposes `POST /resolve`, `POST /approve/{case_id}`, `GET /cases`, `GET /healthz`, protected by an API key.
- **R15.** As the operator, every node, tool call and LLM call is traced in Arize AX, grouped by case.
- **R16.** As the operator, services scale to zero and a budget alert exists.

### Optimise (DL9)
- **R17.** As Finance, I see cost per case for every run. After distillation, cost per case is ≤ 50% of baseline at equal quality (same gate).
- **R18.** As the operator, switching the triage model is a configuration change only.

## Non-functional requirements

| ID | Requirement |
|---|---|
| N1 | p95 latency per case < 10 s, excluding approval wait |
| N2 | Complaint text is scrubbed (emails, phones, URLs, long numbers) before any prompt |
| N3 | Complaint text is treated as data: instructions inside it never change tool permissions or the gate |
| N4 | No narratives committed to the repo; datasets are manifests of IDs and labels |
| N5 | Secrets only in environment / secret manager |
| N6 | Every external call has a timeout and retries |

## Out of scope

See [SOW §5](engagement/02-scoping/12-statement-of-work.md#5-out-of-scope).
