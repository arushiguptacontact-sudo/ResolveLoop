"""Structured outputs the model must return. Labels come from the taxonomy file."""

from __future__ import annotations

from typing import Literal

import yaml
from pydantic import BaseModel, Field

from resolveloop.config import REPO_ROOT

_TAX = yaml.safe_load((REPO_ROOT / "data" / "cfpb" / "product_map.yaml").read_text())
PRODUCTS: tuple[str, ...] = tuple(_TAX["eu_products"])
ISSUES: tuple[str, ...] = tuple(_TAX["eu_issues"])
ProductLabel = Literal[PRODUCTS]  # type: ignore[valid-type]
IssueLabel = Literal[ISSUES]  # type: ignore[valid-type]
Flag = Literal["scam", "vulnerability", "out_of_scope", "account_restriction"]


class TriageOutput(BaseModel):
    product: ProductLabel = Field(description="The Ferrow product the complaint is about.")
    issue: IssueLabel = Field(description="The single best-fitting issue category.")
    flags: list[Flag] = Field(
        default_factory=list,
        description="Only flags the complaint clearly shows, as defined in the instructions "
        "(scam: the customer was tricked into paying or sharing a code; vulnerability: a stated "
        "circumstance such as illness, bereavement, hardship, gambling harm or limited English; "
        "out_of_scope: not about any Ferrow product; account_restriction: Ferrow froze, "
        "blocked or closed the account). Usually empty.")
    urgency: Literal["low", "normal", "high"]
    summary: str = Field(description="One neutral sentence: what happened and what the "
                         "customer wants. No personal data.")


class SqlDraft(BaseModel):
    reasoning: str = Field(description="Which records would prove or disprove the complaint.")
    sql: str = Field(description="One PostgreSQL SELECT over the allowed tables.")


class DraftReply(BaseModel):
    outcome: Literal["upheld", "partly_upheld", "not_upheld", "needs_review"]
    reply: str = Field(description="The full reply to the customer.")
    citations: list[str] = Field(
        description="Every policy cited in the reply, as 'FP-XX-NN §n' exactly as retrieved.")


class RemedyOut(BaseModel):
    kind: Literal["refund", "fee_reversal", "explanation", "escalate"]
    amount_eur: float = Field(0.0, ge=0, description="Amount for refund/fee_reversal, else 0.")
    reason: str = Field(description="Account fact or policy (cite FP-XX-NN §n) supporting it.")


class DecideOutput(BaseModel):
    remedies: list[RemedyOut] = Field(min_length=1)
    rationale: str = Field(description="Two or three sentences linking evidence to remedy.")
