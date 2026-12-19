# Judge calibration grades

**Graded by a model, not a person.** Every row's `grader` is `model:claude-opus-5.5 (not human)`. The engagement plan called for human grades. For this portfolio build the project owner chose to have Claude Opus 5.5 grade the 50 replies instead. Treat the agreement figures in the [eval plan](../../docs/eval-plan.md#judges-and-calibration) as judge-against-a-stronger-model, not judge-against-a-person.

- `claims.csv`: one row per claim the judge extracted. `human_supported` is the grader's Y/N (the column name is kept for the planned human grades).
- `quality.csv`: one row per reply. `human_quality` is the mean of the grader's five 1–5 criterion scores.
- `sheet.local.md`, `notes.local.json`: the grading sheet (complaint text, evidence, drafts) and per-reply notes. Local only, never committed.

Rebuild the sheet from any judged run: `uv run python -m resolveloop.evals.calibrate sheet results/<run>.cases.jsonl`. Report agreement: `... calibrate report results/<run>.cases.jsonl [--rejudge]`.
