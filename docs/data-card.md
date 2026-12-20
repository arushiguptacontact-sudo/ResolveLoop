# Data card

> For reviewers and compliance. It describes every dataset ResolveLoop uses, where it comes from, how it is changed, and what is and isn't published.

## 1. Complaints (real, public, scrubbed)

| | |
|---|---|
| **Source** | CFPB Consumer Complaint Database narratives archive (FOIA electronic reading room), exports 15–21: complaints received Jan–Aug 2026. Narratives were published with consumer consent and scrubbed by the CFPB (names, account numbers and dates replaced with `XXXX`). The CFPB stopped publishing new narratives on 14 Aug 2026 ([ADR 0005](adr/0005-datasets-from-cfpb-archive.md)). |
| **Licence** | US federal government work, public domain. |
| **Size** | 121,394 narratives in the exports, 46,067 after mapping to Ferrow products and filtering (200–4,000 characters, deduplicated). |
| **Fields kept** | Complaint ID, date received, product, sub-product, issue, sub-issue, company response, timely flag, narrative. |

### US → EU mapping

Defined in [`data/cfpb/product_map.yaml`](../data/cfpb/product_map.yaml):
- 5 Ferrow products and 11 issues.
- Excluded: debt collection, mortgages, vehicle and student loans, credit reporting, payday and title loans, virtual currency, money orders, cheque cashing, credit-report issues.

### Changes made to the text

1. **Extra scrubbing:** emails, URLs, phone numbers and 9–19 digit numbers are replaced with `[EMAIL]`, `[URL]`, `[PHONE]`, `[NUMBER]`.
2. **Localisation:** `$` amounts become `€` (numbers unchanged).
3. **Rebranding:** named US banks, card issuers and lenders become "Ferrow Bank". Payment apps and money-transfer services (PayPal, Venmo, Cash App, Western Union, Coinbase, Revolut) become **"Ferrow Pay"**, Ferrow's wallet. That keeps the clue that a complaint is about the payments product: the first live eval showed product accuracy dropping when it was erased. Zelle becomes "instant transfer" and ACH "bank transfer". Matching is case-sensitive, so ordinary words ("chase them up") survive. A second pass works from each row's CFPB respondent name. It takes the first distinctive word (two words when the first is an ordinary word, as in "American Express") in any capitalisation that starts with a capital letter, plus plural and possessive forms, so variants like "CitiBanks", "Sofi Bank" or "TD bank" are caught too. This was added in Week 4 after a failure-mode review found leaked names. Those leaks also caused false `out_of_scope` flags, because the complaint then looked like it was about another firm. The rebuild changed 50 of the 240 CI narratives and left the manifest (IDs, labels, split) byte-identical.

US legal references (EFTA, Reg E, FCRA) are deliberately **left in**. Complaints cite them, and the agent must not apply them.

### Labels

Gold labels are the mapped CFPB product and issue that the **company** filed the complaint under. They can be noisy, so disagreements are inspected at Gate 2.

### Splits

| Split | Size | Use |
|---|---|---|
| Golden CI | 240 (48 per product) | Every pull request |
| Golden holdout | 60 (12 per product) | Gates 2, 4, 5 only, never in CI |
| Discovery sample | 80 | Read during discovery; not used for scoring |
| Training pool | ~45,700 | Week 5 distillation (golden and holdout excluded) |

Sampling: 60 per product, issues proportional with a floor of 2, seed `20261217`.

## 2. Customers, accounts and transactions (synthetic)

Generated per complaint by [`datasets/synth.py`](../src/resolveloop/datasets/synth.py), deterministically from the complaint ID:
- **One customer:** no real name ("Customer 7f3a"), a country from NL/DE/GB/IE.
- **Accounts:** a current account plus the complaint's product account.
- **Ordinary activity:** about 90 days of salary, rent and card spending.
- **Key records:** the transactions, fees, promotions or account states the complaint is about. Amounts come from the narrative where present, and dates are relative to the received date. The status follows keywords: closed, restricted, pending or returned. A duplicate is added if the text says "twice".

**Seeded answers.** `cases.expected` stores the key transaction IDs, amount, account status and promotion. It is owner-only, so the agent's read-only role can't read it.

**Current size:** 380 cases, 684 accounts, 9,636 transactions, 18 promotions. 36 cases have no key transaction (for example credit applications) and are excluded from SQL correctness.

**Limitations:**
- Rule-based extraction can miss the complaint's true subject when a narrative is vague or multi-issue.
- Bank holidays are not modelled.
- These are measured in the failure-mode report (Week 4).

## 3. Policies (fictional)

37 documents in [`data/policies/`](../data/policies/): 36 Ferrow policies and a paraphrased FCA DISP summary, chunked by section into 118 retrieval passages. Fictional; not legal advice.

## 4. What is published, and what is not

| Item | In the public repo? |
|---|---|
| Golden manifest (complaint IDs, labels, split) | Yes |
| Dataset statistics (`data/cfpb/stats.json`) | Yes |
| Narratives, local datasets, CFPB archive files | **No** (git-ignored; rebuilt locally from the public archive) |
| Per-case eval records with draft replies (`results/*.cases.jsonl`) | **No** |
| Aggregate eval results (`results/*.json`) | Yes |
| Narratives in the private database (`cases.narrative`, owner-only) | Private database only |

## 5. Where personal data could flow, and the control at each point

| Flow | Control |
|---|---|
| Model provider (OpenRouter) | Scrubbed text only ([ADR 0003](adr/0003-openrouter.md)) |
| Traces (Arize AX) | Scrubbed text; retention matched to logs (30 days) ([ADR 0004](adr/0004-arize-ax.md)) |
| Signal miner | Public job listings only, never narratives |
| Screenshots and demo video | Only the snippet a scene needs |

## Distillation set (Week 5)

3,300 complaints from the training pool (never golden or holdout; the discovery sample excluded) with CFPB product and issue labels plus teacher-generated flags, urgency and summary. The repo commits only [`data/distill/manifest.jsonl`](../data/distill/manifest.jsonl) (IDs and labels) and [`stats.json`](../data/distill/stats.json). The training files with narratives stay local and in a private Cloud Storage bucket in europe-west4 for the training job.

Teacher agreement with the CFPB labels on the 3,300 rows: product 0.753, issue 0.426. On 150 held-out rows the trained model scored product 0.740 and issue 0.573 ([`distill-llama3b-val.json`](../results/distill-llama3b-val.json)). Results on the golden set are in the [model card](model-card.md).

## Hosted copies (Week 6)

The live demo database (Neon, Frankfurt) and the Databricks port (Lakebase, Unity Catalog) hold **only the 40 synthetic scenarios** (`evals/scenarios/*.yaml`, written for this project) and the policy pack. No CFPB narrative leaves the local machine, apart from the private training bucket ([ADR 0006](adr/0006-distillation-model-and-compute.md)). They are set up by `resolveloop.db.provision`, which seeds nothing else.
