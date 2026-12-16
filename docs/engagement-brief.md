# Engagement brief: Ferrow Bank complaints

> **Fictional engagement.** Ferrow Bank and its people are invented. Complaint evidence is real (public CFPB narratives, Jan–Aug 2026, mapped to EU products), cited by complaint ID. One-page summary of the [engagement pack](engagement/README.md).

## The client and the problem

Ferrow Bank is an EU neobank (NL licence, FCA-regulated UK entity). Its complaints team keeps missing response deadlines. Complaints arrive as free text. Handlers spend about **26 of every 43 hands-on minutes** classifying, looking up transactions and finding policy before they can decide ([current state](engagement/01-discovery/04-current-state.md)).

## What discovery found (80 real complaints read)

- **Decisions without reasons:** 14 of 80. Customers were told no and not why.
- **Lookups settle many cases:** 13 of 80, and 9 of those involve refunds over €200, which need a second-person approval.
- **Money stuck** in frozen or closed accounts: 14 of 80.
- **Routing, not resolving:** 7 scams, 6 vulnerability signals and 2 out-of-scope complaints.
- **Risks in the text:** complaints cite US law (5) and contain template artefacts (2).

Detail: [pain points](engagement/01-discovery/05-pain-points.md).

## Stakeholders

Ines Varga (Head of Complaints, sponsor), Tom Okafor (Team Lead), Priya Raman (Compliance & Risk, veto), Jonas Becker (Data & Platform), Elena Rossi (Finance). Who decides what: [RACI](engagement/01-discovery/02-stakeholders.md).

## Constraints

- **Deadlines:** 15 business days for payment-services complaints, 8 weeks otherwise.
- **Final responses** must give reasons and the ombudsman referral.
- **Refunds over €200** need human approval, enforced outside the model.
- **Personal data:** minimised and scrubbed.
- **Access and cost:** read-only, least privilege, and everything scales to zero.

Detail: [constraints and risks](engagement/01-discovery/07-constraints-and-risks.md).

## The engagement

- **Scope:** a five-step agent (triage, investigate, decide, gate, respond) that prepares every case for a handler.
- **Eval bar:** agreed before any code.
- **Gates:** five, over six weeks. Discovery readout: **go** ([readout](engagement/01-discovery/08-discovery-readout.md)).
- **Scoping:** [SOW](engagement/02-scoping/12-statement-of-work.md), [success criteria](engagement/02-scoping/13-success-criteria.md), [RAID](engagement/02-scoping/14-raid-log.md).
- **Gate 1:** passed with conditions ([sign-off](engagement/02-scoping/16-gate1-signoff.md)).
