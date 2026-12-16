# 07 · Constraints and risks

> Fictional engagement. Ferrow Bank is invented. Regulatory references describe the public rules as the FDE understands them; **Compliance (Priya Raman) confirms them before Gate 1**. This is not legal advice.

## Regulatory and operating constraints

| Constraint | What it means for the agent | Owner |
|---|---|---|
| **Response deadlines (FCA DISP 1.6).** Final response within 8 weeks. For complaints about rights and obligations under the Payment Services Regulations, 15 business days (up to 35 with a holding reply in exceptional circumstances). | Triage sets the deadline **per complaint**. Current account, card and payment complaints mostly fall under the 15-day rule, savings and loans under 8 weeks. Getting this wrong is a breach, so deadline correctness is an eval metric. | Priya |
| **Final response content (DISP).** The reply must explain the outcome and the customer's right to refer to the Financial Ombudsman Service. | The reply template always includes outcome, reasons, remedy and the FOS referral wording. The grounding check covers reasons. | Priya |
| **Consumer Duty and vulnerable customers.** | Triage flags vulnerability signals (6 of 80 in the read-through). Flagged cases change tone and always go to a human. | Priya, Tom |
| **Refund control: over €200 needs a second person.** | Enforced by a **deterministic gate outside the model**: the agent can propose but cannot execute. €200 exactly passes; €200.01 pauses. | Priya |
| **Data protection (GDPR / UK GDPR).** Data minimisation, purpose limitation. | Scrub before prompts, read-only lookups scoped to the complaint's customer, no narratives in vendor research or public material, trace retention agreed. | Jonas, Priya |
| **EU AI Act.** | Positioning to confirm: a complaint-drafting assistant with human approval, outside the Annex III high-risk uses as scoped (no creditworthiness decisions). Record the reasoning, keep the human in the loop, and be transparent with staff. | Priya |
| **APP scam reimbursement rules.** | Scam cases (7 of 80) are escalated with the reimbursement policy cited, not decided by the agent. | Priya |
| **Least privilege and cost.** | Read-only DB role, allow-listed tables, scale-to-zero services, budget alert. | Jonas |

## Engagement risks (seed for the RAID log)

| Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|
| The public complaint source changes: CFPB removed narratives from the live database in Aug 2026 | Happened | High | Archive exports downloaded and kept locally; manifest pins the exact IDs; synthetic complaint generator as fallback | FDE |
| The agent applies the law a complaint cites (US EFTA, Reg E, FCRA) instead of Ferrow policy | Medium | High | Policy-only retrieval corpus; eval scenarios with US-law claims | FDE |
| Prompt injection via complaint text (template artefacts seen in 2 of 80) | Medium | High | Complaint text treated as data; deterministic gate; injection scenarios | FDE |
| Refund executed without approval | Low | Very high | Gate outside the model; zero-violation metric; CI blocks any violation | FDE, Priya |
| Judges overfit to their own rubric | Medium | Medium | 50 human grades from Tom's team; 20% holdout outside CI; re-check every 2 weeks | FDE, Tom |
| Scope sprawl (three platform ports) | High | Medium | One deep port; the others one page each; change control | FDE, Ines |
| Model cost too high at volume | Medium | High | Cost per case measured from Gate 2; distillation in Week 5 | FDE, Elena |
| Access (read-only role, cloud project) late | Medium | Medium | Synthetic data and local stack first; escalate at Friday status | Jonas |
