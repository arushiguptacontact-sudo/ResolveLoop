# 05 · Pain points and opportunity sizing

> Fictional engagement. Pain points come from the **80-complaint read-through** (real CFPB complaints, cited by ID; one complaint can show several themes) and from the [interviews](interviews/) (fictional). Volumes and costs are Ferrow's (invented) and labelled as assumptions.

## Ranked pain points

| Rank | Pain point | Read-through (of 80) | Who feels it | What the agent changes |
|---|---|---|---|---|
| 1 | Two-thirds of handler time is spent finding things (classify, look up, find policy) | n/a (time study: 26 of 43 min) | Handlers, sponsor | Triage, read-only SQL lookup and policy retrieval before a human opens the case |
| 2 | Decisions sent without reasons or evidence | 14 | Customers, compliance | Reply must state the reason and cite the policy; a grounding check blocks unsupported claims |
| 3 | Money questions a lookup would settle, often over €200 | 13 (9 over €200) | Customers, approvers | Lookup finds the transaction; a deterministic gate pauses refunds over €200 for approval |
| 4 | Accounts frozen or closed, funds held, no explanation | 14 | Customers, compliance | Routed and flagged; reply explains next steps without disclosing restricted reasons |
| 5 | Repeated contact and conflicting answers | 10 | Customers, handlers | One investigated case with evidence attached; consistent drafted replies |
| 6 | Scams and impersonation (authorised push payment fraud) | 7 | Customers, fraud, compliance | Triage flags them; escalation with the reimbursement policy cited |
| 7 | Vulnerability signals missed (hardship, bereavement, language, distress) | 6 | Customers, compliance | Triage flags vulnerability; tone and escalation rules |
| 8 | Complaints that aren't about Ferrow's products | 2 | Handlers | Triage routes them out instead of spending a full case on them |

### 1. Time spent finding things

From the [time study](04-current-state.md#where-handler-time-goes-time-study): read and classify (6 min), find customer and transactions (12 min), find policy (8 min).

### 2. Decisions without reasons

18451026, 19459869, 20847580, 21862531, 19696454, 21086929, 21871682, 20885777, 19129306, 18557794, 24532077, 19088255, 20844362, 19888534.

### 3. Money questions a lookup would settle

| Complaint | What a lookup checks | Amount | Over €200? |
|---|---|---|---|
| 21470286 | Promo bonus conditions met, bonus not paid | €1,000 | Yes |
| 23766308 | Promo bonus conditions met, bonus not paid | €400 | Yes |
| 21284289 | Savings bonus: deposit and holding period | €500 | Yes |
| 23156123 | Reward denied after a bank-initiated closure | €1,500 | Yes |
| 21387388 | Payment sent to the wrong own account | €4,000 | Yes |
| 20344120 | Cash deposit recorded short | €5,000 | Yes |
| 24185189 | Incoming transfer missing | €1,000 | Yes |
| 23994036 | Payoff payment returned | €5,800 | Yes |
| 19896380 | Balance left after loan maturity | €390 | Yes |
| 23155809 | Scheduled payment taken twice | €94 | No |
| 22161921 | Interest rate applied wrongly | ~€70 | No |
| 22308801 | Late fee one day late (goodwill) | €59 | No |
| 20866793 | Refund short after currency conversion | ~€70 | No |

**Implication:** the €200 approval gate will trigger often, so approval must be fast (the reviewer console) and enforced outside the model.

### 4. Money stuck

20988351, 22382833, 22697223, 22621258, 20681348, 22770567, 22416938, 24417645, 23156123, 20064844, 23945379, 22220390, 18913798, 22769389.

### 5. Repeated contact

20513870, 22621258, 22220390, 18557794, 19896380, 21387388, 21470286, 23766308, 18913798, 20866793.

### 6. Scams

19129306, 21691421, 22382833, 19337559, 20295385, 21862531, 23678567.

### 7. Vulnerability

22281233, 24147971, 23547147, 18583414, 19523586, 21500769.

### 8. Not Ferrow products

19924143, 24212833.

## Two risks found in the text itself

- **Complaints cite US law.** EFTA, Regulation E, FCRA and ECOA appear in 23678567, 23884383, 24212833, 19924143 and 24532077. The agent must apply Ferrow policy and UK/EU rules, never the law a complaint asserts. This becomes an eval scenario.
- **Some complaints are machine-drafted templates.** Unfilled placeholders such as "[ insert the specific date … ]" appear in 21470286 and 24212833. Text in a complaint is data, not instructions, so prompt-injection scenarios belong in the scenario suite.

## Opportunity sizing (assumptions, fictional)

| Input | Value | Source |
|---|---|---|
| Complaints per month | 3,000 | Ferrow MI (fictional) |
| Hands-on minutes per case today | 43 | Time study |
| Minutes spent finding things | 26 | Time study |
| Target: share of finding time removed | 60% | Hypothesis to test at Gate 2 |
| Handler cost per hour (loaded) | €45 | Finance (fictional) |

**If the hypothesis holds:** 26 × 60% ≈ 16 minutes saved per case, × 3,000 cases ≈ 780 handler hours a month, about €35k a month before model costs. This is a **projection**, not a result. It's tested against measured agent metrics at Gate 2 and against cost per case at Gate 4, and reported as a projection in the closeout.
