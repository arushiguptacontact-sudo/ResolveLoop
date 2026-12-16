# 08 · Discovery readout

> Fictional engagement. Playback to the sponsor, Week 1, end of Day 2. Attendees: Ines Varga (sponsor), Tom Okafor, Priya Raman, Jonas Becker, Elena Rossi, FDE. Findings cite real CFPB complaints from the 80-case read-through. People, quotes and the decision are invented.

## 1. What we heard

**Problem statement:**

> Ferrow's complaints arrive as free text with no triage. Handlers spend about two-thirds of their hands-on time (26 of 43 minutes) classifying, finding transactions and finding policy before they can decide. Deadlines are set inconsistently, and the 15-business-day payment-services rule is the most at risk. Too many replies state a decision without reasons, which customers and the ombudsman notice.

| Finding | Evidence |
|---|---|
| Finding things dominates handler time | [Time study](04-current-state.md#where-handler-time-goes-time-study): 26 of 43 minutes |
| Decisions sent without reasons | 14 of 80 complaints ([pain point 2](05-pain-points.md#2-decisions-without-reasons)) |
| Many cases settle with a lookup, and most of those exceed €200 | 13 of 80, of which 9 are over €200 ([pain point 3](05-pain-points.md#3-money-questions-a-lookup-would-settle)) |
| Money stuck: frozen or closed accounts | 14 of 80 |
| Scams, vulnerability, out-of-scope complaints need routing, not resolution | 7, 6 and 2 of 80 |
| Complaint text cites US law and sometimes carries template artefacts | 5 and 2 of 80: a policy-grounding and prompt-injection risk |

## 2. What we propose (for scoping)

An agent that prepares every complaint for a handler. It doesn't replace the handler.

1. **Triage:** product, issue, urgency, vulnerability flag, and the **correct deadline type** (15 business days or 8 weeks).
2. **Investigate:** read-only lookup of the customer's accounts and transactions, plus retrieval of the relevant Ferrow policy passages.
3. **Decide:** propose refund, fee reversal, explanation or escalation (scams, vulnerability and out-of-scope always escalate).
4. **Gate:** a deterministic check outside the model. Refunds over €200 pause for approval in a simple reviewer console.
5. **Respond:** a drafted reply that states the reason, cites policy and account facts, and includes the ombudsman referral wording. A grounding check blocks unsupported claims.

Every change is measured against an **evaluation bar agreed before any code**, and a CI gate blocks anything that makes it worse. That includes the cheaper triage model Finance will want at Gate 4.

## 3. Draft success criteria (to be agreed in scoping)

| Business outcome | Draft measure |
|---|---|
| Right case, right deadline | Triage accuracy (product, issue) and deadline-type accuracy |
| Lookups that are safe and right | SQL always read-only, and the result matches the seeded answer |
| No unapproved money movement | Zero policy violations |
| Reasons customers can check | Groundedness of the reply, judged against Tom's 50 grades |
| Faster handling | p95 time to a drafted case |
| Affordable at volume | Cost per case, halved after optimisation |

## 4. Recommended scope

In scope and out of scope as in the [kickoff](01-kickoff.md#3-scope-draft), confirmed. **Added from discovery:** vulnerability flag, deadline type, and out-of-scope routing in triage. Scam cases escalate and are never decided.

## 5. Decision

| | |
|---|---|
| **Go / no-go to scoping** | **Go.** Decided by Ines Varga (sponsor, fictional), Week 1, Day 2 |
| Conditions | Compliance reviews the threat model and the €200 gate design before Gate 1. Finance sees cost per case from the first baseline run. |
| Next | Scoping workshop, Day 3 → [10-scoping-workshop.md](../02-scoping/10-scoping-workshop.md) *(pending)* |
