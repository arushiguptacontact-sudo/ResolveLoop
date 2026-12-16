# 02 · Stakeholders and RACI

> Fictional engagement. Ferrow Bank and everyone named here are invented.

## Stakeholder map

| Stakeholder | Role | What they want | What worries them | Influence | Interest |
|---|---|---|---|---|---|
| **Ines Varga** | Head of Complaints, **sponsor** | Deadlines met, consistent replies, fewer escalations to the ombudsman | Buying a demo that never reaches production | High | High |
| **Tom Okafor** | Complaints Team Lead (speaks for the handlers) | Less hunting for data and policy, drafts they can trust | Being blamed for an AI's wrong answer, more review work rather than less | Medium | High |
| **Priya Raman** | Compliance & Risk | Every reply defensible, deadlines tracked, refunds controlled, AI use explainable | Unapproved refunds, made-up policy citations, personal data in prompts | High (can veto) | High |
| **Jonas Becker** | Data & Platform | Read-only, least-privilege access, nothing the team has to fix at 3am | SQL that writes or wanders, unmanaged cloud spend | Medium | Medium |
| **Elena Rossi** | Finance business partner | A cost per case that works at Ferrow's volume | Model costs scaling linearly with complaints | Medium | Medium |

**Engagement strategy:**
- **Ines** gets a gate review at every phase and the weekly status.
- **Priya** reviews the policy gate and the threat model before any build (Gate 1), and signs off the eval bar's compliance metrics.
- **Tom** grades the 50 calibration replies, so the judges learn the team's standard.
- **Jonas** approves the read-only role and the cloud budget alert.
- **Elena** receives the cost table at Gate 4.

## RACI for engagement decisions

R = responsible, A = accountable, C = consulted, I = informed.

| Decision | Ines (sponsor) | Tom (handlers) | Priya (compliance) | Jonas (platform) | Elena (finance) | FDE |
|---|---|---|---|---|---|---|
| Problem statement and objectives | A | C | C | I | I | R |
| Scope and out-of-scope (Gate 1) | A | C | C | C | I | R |
| Eval bar and thresholds | A | C | **C (compliance metrics: must agree)** | I | C (cost) | R |
| Refund approval threshold (€200) | I | C | **A** | I | C | R (enforces it) |
| Data access and read-only role | I | I | C | **A** | I | R |
| Judge calibration (50 hand grades) | I | **R** | C | I | I | A |
| Swap triage to the small model (Gate 4) | **A** | I | C | C | C | R |
| Go-live / handover acceptance (Gate 5) | **A** | C | C | C | I | R |
| Scope change requests | **A** | C | C | C | C | R |
