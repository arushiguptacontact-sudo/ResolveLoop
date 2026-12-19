import json

from resolveloop.agent.prompts import TRIAGE_SYSTEM
from resolveloop.agent.schemas import TriageOutput
from resolveloop.datasets.cfpb import Complaint
from resolveloop.distill import build_dataset as bd


def _c(cid="1", product="credit_card", issue="fees_and_interest"):
    return Complaint(complaint_id=cid, date_received="2026-01-01", product_eu=product,
                     issue_eu=issue, cfpb_product="", cfpb_sub_product="", cfpb_issue="",
                     cfpb_sub_issue="", company_response="", timely="", narrative="Late fee.")


def test_target_takes_labels_from_cfpb_and_the_rest_from_the_teacher():
    teacher = TriageOutput(product="current_account", issue="payment_or_transfer",
                           flags=["vulnerability"], urgency="high", summary="A late fee.")
    tgt = bd.target(_c(), teacher)
    assert tgt == {"product": "credit_card", "issue": "fees_and_interest",
                   "flags": ["vulnerability"], "urgency": "high", "summary": "A late fee."}
    TriageOutput.model_validate(tgt)  # what the small model learns is a valid triage output


def test_sft_row_uses_the_agents_own_prompt():
    row = bd.sft_row(_c(), {"product": "credit_card"})
    roles = [m["role"] for m in row["messages"]]
    assert roles == ["system", "user", "assistant"]
    assert row["messages"][0]["content"] == TRIAGE_SYSTEM
    assert "<complaint>" in row["messages"][1]["content"]
    assert json.loads(row["messages"][2]["content"]) == {"product": "credit_card"}


def test_split_is_deterministic_and_about_ten_percent():
    splits = [bd.split_of(str(i)) for i in range(5000)]
    assert splits == [bd.split_of(str(i)) for i in range(5000)]
    assert 0.08 < splits.count("val") / 5000 < 0.12


def test_no_golden_or_discovery_complaint_can_enter_training():
    assert bd.golden_ids() <= bd.excluded_ids()
    if bd.POOL.exists():
        pool_ids = {json.loads(line)["complaint_id"] for line in bd.POOL.open()}
        assert not (pool_ids & bd.golden_ids())  # eval numbers stay uncontaminated
        kept = {c.complaint_id for c in bd.load_pool()}
        assert not (kept & bd.excluded_ids())
