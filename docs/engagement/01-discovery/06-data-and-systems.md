# 06 · Data and systems inventory

> Fictional engagement. Ferrow's systems are invented. The **stand-in data** is real or synthetic as stated, because a portfolio engagement has no access to a real bank's data.

## Inventory

| Data | Ferrow system (fictional) | Owner | Access for the agent | Sensitivity | Stand-in used in this project |
|---|---|---|---|---|---|
| Complaints (free text + intake metadata) | Case tool | Tom Okafor | Read; the agent writes a draft only | High: personal data, financial detail, vulnerability | **CFPB narratives archive** (real, public, CFPB-scrubbed). Jan–Aug 2026, 46,067 complaints after mapping. Extra scrubbing, € localisation, and US firm names replaced with "Ferrow Bank" |
| Customers, accounts, transactions | Core banking read replica | Jonas Becker | **Read-only role**, SELECT on allow-listed tables, always filtered to the complaint's customer | High | **Synthetic** Postgres tables seeded per complaint, so each lookup has a known right answer (Week 2) |
| Complaint and refund policies | Policy wiki | Priya Raman | Read (retrieval) | Internal | **Synthetic Ferrow policy pack** (~30 short policies) plus public complaint-handling rules (FCA DISP excerpts) |
| Refund approvals | Approval inbox (email) | Priya Raman | Write: approval decisions only, through the gate | Medium | Approval table + reviewer console (Week 4) |
| Agent traces | n/a (new) | Jonas Becker | Write | High: contains complaint text | Arize AX, with personal-data scrubbing before prompts |

## Taxonomy: US to EU

The CFPB taxonomy is US-shaped, so it is mapped to Ferrow's products and issues in [`data/cfpb/product_map.yaml`](../../../data/cfpb/product_map.yaml).

| Ferrow product | From CFPB | Pool size |
|---|---|---|
| Current account | Checking account; other banking product | 17,445 |
| Credit card | Credit card (general-purpose and store) | 17,099 |
| Payments and transfers | Mobile wallet; domestic and international transfer; FX | 7,266 |
| Personal loan | Installment loan; personal line of credit | 2,658 |
| Savings account | Savings account; CD | 1,599 |

**Excluded as not a neobank product or too US-specific:** debt collection, mortgages, vehicle loans, student loans, credit reporting, payday and title loans, virtual currency, money orders, cheque cashing, and any credit-report issue.

There are 11 Ferrow issue categories (for example unauthorised transaction, purchase dispute, fees, payment or transfer problem). Full counts are in [`data/cfpb/stats.json`](../../../data/cfpb/stats.json).

## Data handling rules (agreed with Compliance)

1. **Narratives never leave the engagement environment.** The public repo commits only a manifest of complaint IDs and labels (`evals/datasets/golden.manifest.jsonl`). Narratives are rebuilt locally from the public archive.
2. **Scrub before prompts.** Emails, phone numbers, URLs and long numbers are redacted, on top of CFPB's own scrubbing.
3. **No narratives in vendor research.** The signal miner only ever sees public job listings.
4. **No narratives in screenshots or the demo video** beyond the snippet a scene needs.

## Access requests (from kickoff)

A1 and A2 provided via stand-ins. A3 (read-only role) and A4 (cloud project) are due Week 2, Day 1. See the [RAID log](../02-scoping/14-raid-log.md) *(pending)*.
