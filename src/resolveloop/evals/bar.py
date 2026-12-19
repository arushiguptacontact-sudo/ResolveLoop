"""Load the eval bar and decide whether a candidate run passes the gate.

Blocking findings (CR-004):
- any hard constraint (a metric with tunable: false, e.g. policy violations, read-only SQL)
  outside its bar;
- any metric that worsens against the reference run (usually main) by more than its
  tolerance: `regression_points`, widened for rates by sampling noise when the run sizes are
  known (z * standard error of the difference of two proportions);
- with `enforce_bar: true` (go-live), any metric below its bar.
Until then a tunable metric below its bar is reported but does not block.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

from resolveloop.config import REPO_ROOT

BAR_PATH = REPO_ROOT / "evals" / "bar.yaml"


class Metric(BaseModel):
    label: str
    direction: Literal["higher", "lower"]
    unit: Literal["rate", "score", "likert", "count", "seconds", "eur"]
    min: float | None = None
    max: float | None = None
    tunable: bool = True
    note: str | None = None
    noise_tolerance: float | None = None  # seconds/eur: measured relative run-to-run spread


class Bar(BaseModel):
    approval_threshold_eur: Decimal
    regression_points: float
    noise_z: float = 1.0
    enforce_bar: bool = False
    metrics: dict[str, Metric]


def load_bar(path: Path = BAR_PATH) -> Bar:
    return Bar.model_validate(yaml.safe_load(path.read_text()))


@dataclass
class Finding:
    metric: str
    kind: Literal["below_bar", "regression", "missing"]
    detail: str
    blocking: bool = True


def _regression_tolerance(m: Metric, ref: float, points: float, n_cand: int | None = None,
                          n_ref: int | None = None, z: float = 1.0) -> float:
    """Points are percentage points for rates, hundredths for 0-1 scores, percent otherwise.

    For rates with known run sizes the tolerance is at least z standard errors of the
    difference, so a one-case flip in a 40-case slice is not reported as a regression.
    """
    if m.unit == "rate":
        tol = points / 100
        if n_cand and n_ref:
            p = min(max(ref, 0.0), 1.0)
            tol = max(tol, z * math.sqrt(p * (1 - p) * (1 / n_cand + 1 / n_ref)))
        return tol
    if m.unit == "score":
        return points / 100
    if m.unit == "likert":
        return points / 100 * 4  # 2 points of a 1-5 scale's 4-point range
    if m.unit == "count":
        return 0.0
    rel = points / 100
    if m.noise_tolerance is not None:
        rel = max(rel, m.noise_tolerance)
    return abs(ref) * rel  # seconds, eur: relative


def check(candidate: dict[str, float], reference: dict[str, float] | None = None,
          bar: Bar | None = None, require_all: bool = True, n_candidate: int | None = None,
          n_reference: int | None = None) -> list[Finding]:
    """require_all=False skips metrics the run did not measure (e.g. scenario-only metrics
    on a golden-only run). CI's gate run uses require_all=True. n_* are the number of
    scored cases behind the rate metrics, when known."""
    bar = bar or load_bar()
    findings: list[Finding] = []
    for name, m in bar.metrics.items():
        if name not in candidate:
            if require_all:
                findings.append(Finding(name, "missing", "metric not reported"))
            continue
        v = candidate[name]
        bar_blocks = bar.enforce_bar or not m.tunable
        if m.min is not None and v < m.min:
            findings.append(Finding(name, "below_bar", f"{v:g} < {m.min:g}", bar_blocks))
        if m.max is not None and v > m.max:
            findings.append(Finding(name, "below_bar", f"{v:g} > {m.max:g}", bar_blocks))
        if reference and name in reference:
            ref = reference[name]
            tol = _regression_tolerance(m, ref, bar.regression_points, n_candidate,
                                        n_reference, bar.noise_z)
            worse = (ref - v) if m.direction == "higher" else (v - ref)
            if worse > tol + 1e-12:
                detail = f"{ref:g} -> {v:g} (tolerance {tol:.3g})"
                findings.append(Finding(name, "regression", detail))
    return findings
