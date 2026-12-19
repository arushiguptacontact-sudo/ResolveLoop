"""LLM judges for groundedness and reply quality (rubrics in evals/judges/*.md).

Calibrated against 50 human grades in Week 3/4 (evals/human_grades/); agreement is reported
in the eval plan. Judges see the same evidence the agent saw, never the gold labels.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from pydantic import BaseModel, Field

from resolveloop import llm
from resolveloop.agent.nodes import MAX_ROWS_IN_PROMPT
from resolveloop.config import REPO_ROOT

JUDGE_DIR = REPO_ROOT / "evals" / "judges"


class Claim(BaseModel):
    claim: str
    supported: bool
    evidence: str = Field(description="The record or policy citation that supports it, or ''.")


class GroundednessVerdict(BaseModel):
    claims: list[Claim]

    @property
    def score(self) -> float:
        return sum(c.supported for c in self.claims) / len(self.claims) if self.claims else 0.0


class QualityVerdict(BaseModel):
    resolution: int = Field(ge=1, le=5)
    reasons: int = Field(ge=1, le=5)
    next_steps: int = Field(ge=1, le=5)
    tone: int = Field(ge=1, le=5)
    referral: int = Field(ge=1, le=5)
    comment: str

    @property
    def score(self) -> float:
        return (self.resolution + self.reasons + self.next_steps + self.tone + self.referral) / 5


@lru_cache(maxsize=2)
def _rubric(name: str) -> str:
    return (JUDGE_DIR / f"{name}.md").read_text()


def _evidence(result: dict[str, Any]) -> str:
    ok = [r for r in result.get("sql_runs", []) if r.get("ok")]
    rows = ok[-1]["rows"][:MAX_ROWS_IN_PROMPT] if ok else []
    policies = "\n".join(f"[{h['citation']}] {h['text']}" for h in result.get("policy_hits", []))
    return (f"Account records:\n{json.dumps(rows, indent=0)}\n\nPolicy passages:\n{policies}\n\n"
            f"Response deadline (computed by Ferrow's rules, a fact the reply may state): "
            f"{json.dumps(result.get('deadline', {}))}\n"
            f"Gate outcome: {json.dumps(result.get('gate', {}))}\n"
            f"Remedies proposed: {json.dumps(result.get('remedies', []))}")


def judge_input(result: dict[str, Any]) -> str | None:
    """The exact text both judges see. Stored in the gitignored per-case file so the judges
    can be re-run during calibration without re-running the agent."""
    draft = (result.get("draft") or {}).get("reply", "")
    if not draft:
        return None
    return (f"<complaint>\n{result['narrative']}\n</complaint>\n\n{_evidence(result)}\n\n"
            f"<draft_reply>\n{draft}\n</draft_reply>")


def judge_body(body: str | None) -> dict[str, Any]:
    if body is None:
        return {"groundedness": 0.0, "reply_quality": 1.0, "judge_cost_usd": 0.0}
    g, ug = llm.structured("judge", GroundednessVerdict,
                           [("system", _rubric("grounded")), ("human", body)])
    q, uq = llm.structured("judge", QualityVerdict,
                           [("system", _rubric("quality")), ("human", body)])
    return {"groundedness": round(g.score, 4), "reply_quality": round(q.score, 3),
            "unsupported_claims": [c.claim for c in g.claims if not c.supported][:5],
            "claims": [{"claim": c.claim, "supported": c.supported} for c in g.claims],
            "quality_comment": q.comment,
            "judge_cost_usd": round(ug.cost_usd + uq.cost_usd, 6)}


def judge(result: dict[str, Any]) -> dict[str, Any]:
    body = judge_input(result)
    return judge_body(body) | {"judge_input": body}
