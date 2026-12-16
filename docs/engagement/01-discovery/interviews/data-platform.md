# Interview: Data & Platform

> **Fictional.** Jonas Becker and their quotes are invented. Week 1, Day 1 · 30 min.

## Key quotes
- "Read-only, least privilege, and I want to see the SQL before it runs. Ideally I never see it because it can't do anything bad."
- "Whatever you deploy has to scale to zero. I'm not paying for a GPU to sit idle over the weekend."

## How the work happens today
Handlers use a read replica of core banking through an internal screen. There's no API access for tools yet. Traces and logs containing personal data are retained 30 days.

## Pains (ranked)
1. Requests for broad database access that have to be refused.
2. Cloud spend that nobody owns.

## What success looks like (their measure)
A dedicated read-only role with SELECT on allow-listed tables only, queries scoped to one customer, statement timeout, budget alert, and a runbook the platform team can follow.

## Constraints / red lines
No write access from the agent, ever. Secrets in a secret manager, never in the repo. Traces with complaint text are retained no longer than logs (30 days).

## Open questions and follow-ups
- A3: read-only role in the test environment (W2 D1).
- A4: cloud project with a budget alert (W2 D1).
