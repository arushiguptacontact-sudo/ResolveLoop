# Interview: Compliance & Risk

> **Fictional.** Priya Raman and their quotes are invented. Week 1, Day 1 · 30 min. Complaint IDs refer to real CFPB complaints from the read-through.

## Key quotes
- "The €200 rule is not a suggestion to the model. It has to be impossible to break."
- "Every reason in a reply has to be traceable to a policy or a fact on the account. If the model makes up a policy, that's a conduct issue."
- "Payment-services complaints are 15 business days, not 8 weeks. That alone would justify triage."

## How the work happens today
QA samples sent replies after the fact. The deadline type (15 business days or 8 weeks) is set by the handler, inconsistently. Vulnerability flags rely on handlers noticing.

## Pains (ranked)
1. Replies that deny a claim without reasons. This is the pattern in 14 of the 80 complaints read (for example 18451026 and 19459869).
2. Wrong deadline type.
3. Vulnerable customers not flagged (hardship, bereavement, language: 18583414, 23547147, 24147971).
4. Scam cases handled as ordinary disputes (19129306, 21691421).

## What success looks like (their measure)
Zero refunds over the limit without approval, zero invented citations, correct deadline type on every case, and vulnerability flagged and routed to a human.

## Constraints / red lines
- No personal data in prompts beyond what the case needs, and none in vendor tools or public material.
- Complaints citing US law (EFTA, Reg E: 23678567) must be answered under Ferrow policy and UK/EU rules.
- Scam reimbursement decisions stay with people.
- Must review the threat model before build (Gate 1).

## Open questions and follow-ups
- Confirm the threshold semantics: €200.00 passes, €200.01 pauses (Priya, D2).
- Confirm the EU AI Act positioning wording.
