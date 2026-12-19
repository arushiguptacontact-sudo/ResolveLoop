# 40 · Gate 4 review: small-model triage through the same gate

> **Fictional sign-off** by fictional people at a fictional bank. It records how the engagement's fourth gate is closed. It is not a real approval. The model, the eval runs and every number are real ([`gate4.json`](../../../results/gate4.json)).

| | |
|---|---|
| **When** | Week 5, Day 5 · 45 minutes |
| **Attendees** | Ines Varga (sponsor) · Elena Rossi (Finance) · Priya Raman (Compliance & Risk) · Jonas Becker (Data & Platform) · FDE |
| **Gate criterion** | Distilled triage passes the same CI gate as any other change, at ≤ 50% of the all-frontier cost per case (CR-003) |

## What was tried

The triage step was distilled into Llama 3.2 3B Instruct with a LoRA adapter, using 2,967 CFPB complaints. Product and issue labels came from CFPB; flags, urgency and summary came from Haiku. The model was served with vLLM. Only the triage node changed; every other node, the €200 gate and the guards stayed the same. Details are in the [model card](../../model-card.md).

Training ran on a free Colab T4. Google refused GPU quota for the new cloud project (RAID I23), so the planned Cloud Run L4 job never ran. Cost is priced as if the same T4 were rented on GCP.

## Result

| | All-frontier | Balanced (today) | Distilled |
|---|---|---|---|
| Product accuracy | 0.717 | 0.717 | 0.633 ❌ |
| Issue accuracy | 0.533 | 0.450 | 0.533 |
| SQL correctness | 0.769 | 0.673 | 0.788 |
| Policy violations | 0 | 0 | 0 |
| Escalation recall (40 scenarios) | n/a | 1.00 | 0.80 ❌ |
| p95 latency | 14.3 s | 15.4 s | 16.3 s ❌ |
| Cost per case | €0.0313 | €0.0125 (40%) | €0.0133 (43%) |

60-case dev slice and 40 scenarios; all three use the same judges (rubric v2). ❌ = blocked by the CI gate (CR-004).

**The gate blocked it.** It met the cost target but failed on quality:
- **Escalation recall fell to 0.80.** The model missed a vulnerable customer with limited English, who was paid €2.50 with no handler review, and a dispute with a letting agency that is outside Ferrow's scope.
- **Product accuracy fell 8 points.**
- **p95 latency was 2 s slower** than the frontier reference.

It did better in two places: issue accuracy matched the frontier agent, 8 points above Haiku, and it passed all 10 adversarial scenarios.

## The finding that matters to Finance

Distilling triage cannot halve cost, at any quality:
- Haiku triage already costs $0.0003 per case, 2.3% of a Balanced case.
- The cost target was met in Week 3 by routing, not here. Haiku runs the tool loop, and Sonnet writes only the customer reply (CR-003).
- A rented GPU would only be cheaper than Haiku at about **1,700 triage calls an hour**, kept up around the clock. Ferrow's planning volume is **3,000 complaints a month**.

Elena: "So the cheap version is the one we already have. Good. I'd rather know that than pay for a GPU to save a fraction of a cent."

## Decision

**Gate 4: not passed by the distilled model.** It stays out of production. The Balanced profile, with Haiku triage, is the production configuration. It meets the CR-003 cost target (40% of all-frontier) and does not regress on safety.

Priya asked that the missed vulnerability case be kept as evidence, whatever model triages. A vulnerable customer reached an automatic payment because one flag was missed. The deterministic gate can only act on the flags it receives.

| Condition / follow-up | Owner | Due |
|---|---|---|
| Deterministic backstop for vulnerability cues (limited English, bereavement, illness) ahead of the gate, for any triage model | FDE | Next phase |
| Reopen self-hosted triage if volume, data residency or a custom taxonomy changes the economics ([model card](../../model-card.md#cost-when-would-self-hosting-pay)) | Elena, Ines | On trigger |
| Latency decision (CR-002), still open: every profile is 14–16 s p95 against 10 s | Ines, with Tom | Week 6 closeout |
| Human grades (I18) and label adjudication (CR-005) | Tom, Ines | Week 6 closeout |
| Live URL on the GCP project, CPU only (D4) | Jonas | Week 6 |

**Signed (fictional):**
- Ines Varga, Head of Complaints, sponsor: accepted. Balanced stays in production; the distilled model is not deployed.
- Elena Rossi, Finance: satisfied that cost per case is 40% of the frontier reference, and that the volume at which self-hosting would pay is documented.
- Priya Raman, Compliance & Risk: satisfied that the gate caught the missed vulnerability flag before release.

## Next

Week 6: handover. Databricks port, AWS and NVIDIA port notes, runbook, closeout and the public demo.
