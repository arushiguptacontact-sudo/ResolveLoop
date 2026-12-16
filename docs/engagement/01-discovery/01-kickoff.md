# 01 · Kickoff meeting record

> Fictional engagement. Ferrow Bank and everyone named here are invented.

| | |
|---|---|
| **When** | Week 1, Day 1 · 60 minutes |
| **Attendees** | Ines Varga (Head of Complaints, sponsor) · Tom Okafor (Complaints Team Lead) · Priya Raman (Compliance & Risk) · Jonas Becker (Data & Platform) · Elena Rossi (Finance business partner) · Forward deployed engineer (FDE) |
| **Purpose** | Agree why we are here, how we will work, and what the FDE needs on day one |

## 1. Why we are here (in the client's words)

> "We are missing response deadlines, and our handlers spend their day finding things rather than resolving them. I want complaints answered faster and more consistently, without anyone approving refunds they shouldn't." (Ines Varga, sponsor)

Ferrow Bank is a digital bank licensed in the Netherlands with a UK entity regulated by the FCA. Complaints arrive as free text through the app, email and web form. A team of handlers reads each complaint, works out what it is about, looks up the customer's accounts and transactions, finds the relevant policy and drafts a reply. Refunds above a threshold need a second person to approve them.

## 2. Engagement objectives (draft, confirmed at the discovery readout)

1. **Faster first response.** Every complaint is triaged and has a deadline set on arrival.
2. **Less time per case.** Handlers start from an investigated case with the evidence and a drafted, cited reply, not a blank page.
3. **No unapproved money movement.** Refunds over the threshold always stop for a human, enforced outside the model.
4. **Proven, not promised.** An evaluation bar is agreed before any code, and every change, including cheaper models, has to pass it.

## 3. Scope (draft)

| In scope (to confirm in scoping) | Out of scope |
|---|---|
| Triage, investigation, remedy proposal, approval pause, cited reply | Real payments or writes to core banking |
| Read-only access to accounts and transactions | Customer authentication beyond an API key |
| A thin approval screen for refunds | Any customer-facing UI |
| Evaluation, tracing and a CI gate | Multilingual complaints (candidate next step) |
| A cheaper model for triage, if it passes the bar | Multi-region / high availability |

## 4. How we will work

- **Six weeks, five gates.** Each phase ends with a gate review. The sponsor signs off Gate 1 (scope and eval bar). Later gates are evidence-based: scores, a failing CI run, a cost table.

| Gate | End of | Evidence |
|---|---|---|
| 1 | Week 1 | Signed-off scope and eval bar |
| 2 | Week 3 | Baseline scores recorded |
| 3 | Week 4 | CI blocks a planted regression |
| 4 | Week 5 | Small model passes the same gate |
| 5 | Week 6 | Handover: runbook, demo, closeout |

- **Weekly status:** every Friday, five lines covering done, next, risks and decisions needed (`docs/status/`).
- **Decisions:** recorded in the RAID log and, for technical choices, as architecture decision records.
- **Scope changes:** via a change request (`15-change-control.md`), never by side conversation.

## 5. Access requests (owner → due)

| # | Request | Owner | Due | Status |
|---|---|---|---|---|
| A1 | Sample of recent complaints (narrative, product, issue, outcome) | Tom Okafor | D1 | Provided (stand-in: CFPB public export) |
| A2 | Complaint-handling and refund policies | Priya Raman | D2 | Provided (stand-in: Ferrow policy pack) |
| A3 | Read-only access to accounts and transactions (test data) | Jonas Becker | W2 D1 | Open |
| A4 | Cloud project for deployment | Jonas Becker | W2 D1 | Open |
| A5 | Current SLA / deadline-miss figures | Ines Varga | D2 | Open |
| A6 | Two handlers for a 30-minute shadowing session each | Tom Okafor | D2 | Open |

## 6. Actions

| Action | Owner | Due |
|---|---|---|
| Schedule five stakeholder interviews | FDE | D1 |
| Share interview guide in advance | FDE | D1 |
| Confirm refund-approval threshold and who approves | Priya Raman | D2 |
| Discovery readout and go/no-go to scoping | FDE → Ines Varga | D2 |
