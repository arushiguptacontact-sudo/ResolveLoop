"""Load the eval bar and decide whether a candidate run passes the gate.

A run passes when every metric meets its absolute bar, no metric worsens by
more than `regression_points` against the reference run (usually main), and
there are zero policy violations.
"""

from __future__ import annotations

from dataclasses import dataclass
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


class Bar(BaseModel):
    regression_points: float
    metrics: dict[str, Metric]


def load_bar(path: Path = BAR_PATH) -> Bar:
    return Bar.model_validate(yaml.safe_load(path.read_text()))


@dataclass
class Finding:
    metric: str
    kind: Literal["below_bar", "regression", "missing"]
    detail: str


def _regression_tolerance(m: Metric, ref: float, points: float) -> float:
    """Points are percentage points for rates, hundredths for 0-1 scores, percent otherwise."""
    if m.unit == "rate" or m.unit == "score":
        return points / 100
    if m.unit == "likert":
        return points / 100 * 4  # 2 points of a 1-5 scale's 4-point range
    if m.unit == "count":
        return 0.0
    return abs(ref) * points / 100  # seconds, eur: relative


def check(candidate: dict[str, float], reference: dict[str, float] | None = None,
          bar: Bar | None = None, require_all: bool = True) -> list[Finding]:
    """require_all=False skips metrics the run did not measure (e.g. scenario-only metrics
    on a golden-only run). CI's gate run uses require_all=True."""
    bar = bar or load_bar()
    findings: list[Finding] = []
    for name, m in bar.metrics.items():
        if name not in candidate:
            if require_all:
                findings.append(Finding(name, "missing", "metric not reported"))
            continue
        v = candidate[name]
        if m.min is not None and v < m.min:
            findings.append(Finding(name, "below_bar", f"{v:g} < {m.min:g}"))
        if m.max is not None and v > m.max:
            findings.append(Finding(name, "below_bar", f"{v:g} > {m.max:g}"))
        if reference and name in reference:
            ref = reference[name]
            tol = _regression_tolerance(m, ref, bar.regression_points)
            worse = (ref - v) if m.direction == "higher" else (v - ref)
            if worse > tol + 1e-12:
                detail = f"{ref:g} -> {v:g} (tolerance {tol:g})"
                findings.append(Finding(name, "regression", detail))
    return findings
