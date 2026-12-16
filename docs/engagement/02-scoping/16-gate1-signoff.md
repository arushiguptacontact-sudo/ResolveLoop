# 16 · Gate 1 review and sign-off

> **Fictional sign-off** by fictional people at a fictional bank. It records how the engagement's first gate is closed. It is not a real approval.

| | |
|---|---|
| **When** | Week 1, Day 5 · 45 minutes |
| **Attendees** | Ines Varga (sponsor) · Priya Raman (Compliance & Risk) · Jonas Becker (Data & Platform) · Tom Okafor (handlers) · FDE |
| **Gate criterion** | Spec and eval bar written and agreed before any agent code |

## Evidence reviewed

| Item | Link | Result |
|---|---|---|
| Discovery readout (go) | [08-discovery-readout.md](../01-discovery/08-discovery-readout.md) | ✔ |
| Solution proposal | [11-solution-proposal.md](11-solution-proposal.md) | ✔ Option C accepted |
| Statement of work | [12-statement-of-work.md](12-statement-of-work.md) | ✔ v1.0 |
| Success criteria / eval bar | [13-success-criteria.md](13-success-criteria.md) · [`evals/bar.yaml`](../../../evals/bar.yaml) | ✔ Compliance metrics agreed by Priya |
| Requirements | [requirements.md](../../requirements.md) | ✔ |
| Design and threat model | [design.md](../../design.md) | ✔ Reviewed by Priya and Jonas |
| Task plan | [tasks.md](../../tasks.md) | ✔ |
| Golden set (300, 20% holdout) | [`golden.manifest.jsonl`](../../../evals/datasets/golden.manifest.jsonl) · [stats](../../../data/cfpb/stats.json) | ✔ |
| Policy pack | [`data/policies/`](../../../data/policies/) | ✔ Priya to confirm wording of FP-AC-03 (restrictions) by Week 3 |
| RAID log | [14-raid-log.md](14-raid-log.md) | ✔ |

## Decision

**Gate 1: passed, with conditions.**

| Condition | Owner | Due |
|---|---|---|
| Read-only DB role and cloud project available (D3, D4) | Jonas | W2 D1 |
| Wording for restricted-account replies (no tipping off) | Priya | W3 |
| Tom's team grades 50 replies | Tom | W3 |

**Signed (fictional):**
- Ines Varga, Head of Complaints, sponsor: approved
- Priya Raman, Compliance & Risk: compliance metrics and gate design agreed

## Next

Week 2: first working slice, with one complaint end to end, deployed with tracing. See [tasks.md](../../tasks.md#week-2).
