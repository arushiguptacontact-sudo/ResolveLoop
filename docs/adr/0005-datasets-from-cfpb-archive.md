# ADR 0005 · Golden set from the CFPB narratives archive, committed as a manifest

**Status:** accepted (Week 1) · **Deciders:** FDE, Priya Raman (fictional)

## Context
The scope relied on CFPB complaint narratives. On 14 Aug 2026 the CFPB stopped publishing narratives in the live database (API release 24); the live bulk export is metadata only. Narratives received 1 Dec 2011 – 14 Aug 2026 remain public as period exports in the CFPB FOIA reading room. Narratives are real people's (scrubbed) stories.

## Decision
- **Source:** CFPB FOIA narratives archive, exports 15–21 (complaints received Jan–Aug 2026), downloaded by `data/cfpb/download.py`.
- **Mapping:** US products/issues mapped to Ferrow's 5 products and 11 issues (`data/cfpb/product_map.yaml`). Everything else is excluded.
- **Cleaning:** extra scrubbing (emails, phones, URLs, long numbers); `$` → `€`; US firm names → "Ferrow Bank".
- **Sampling:** 300 complaints, 60 per product, issues proportional with a floor; 20% holdout stratified by product; fixed seed.
- **Privacy:** the repo commits only `evals/datasets/golden.manifest.jsonl` (IDs, labels, split). Narratives are rebuilt locally by `sample.py materialise`. CI downloads the archive exports it needs.

## Alternatives
- **Commit narratives:** simplest, but redistributes personal stories in a public repo.
- **Fully synthetic complaints:** no real messiness, no free ground truth. Kept as a fallback generator.

## Consequences
Reproducible from public data; labels are free ground truth for triage. Labels are the *company's filing categories*, which can be noisy: measured at Gate 2 by inspecting disagreements.
