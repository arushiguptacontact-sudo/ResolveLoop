# ADR 0007 · Local embeddings for policy retrieval

**Status:** accepted (Week 2) · **Deciders:** FDE

## Context
Policy retrieval needs embeddings for ~120 policy sections and one query per case. Options: an embeddings API, or a local model.

## Decision
**fastembed** (ONNX runtime, CPU) with **BAAI/bge-small-en-v1.5** (384 dimensions), stored in pgvector with an HNSW cosine index. The model is baked into the container image at build time.

## Alternatives
- **Embeddings via an API:** another key, another per-query cost, and retrieval would break whenever the key does (it did in Week 2: the OpenRouter key hit its limit).
- **Larger local models:** better recall at a higher image size and cold-start cost. Not needed at ~120 chunks; revisit if retrieval misses show up in the failure-mode report.

## Consequences
Retrieval is free, deterministic and works offline and in CI. Spot checks on four queries returned the expected policy first or second (FP-DS-02, FP-AC-02, FP-FE-02). Retrieval quality is measured through tool-call correctness and groundedness from Week 3.
