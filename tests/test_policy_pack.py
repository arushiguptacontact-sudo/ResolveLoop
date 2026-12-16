import re

import yaml

from resolveloop.config import REPO_ROOT

PACK = REPO_ROOT / "data" / "policies"
TAXONOMY = yaml.safe_load((REPO_ROOT / "data" / "cfpb" / "product_map.yaml").read_text())
REF = re.compile(r"\b(FP-[A-Z]{2}-\d{2})(?:\s§(\d+))?")


def _load():
    out = {}
    for p in sorted(PACK.rglob("*.md")):
        if p.name == "README.md":
            continue
        _, front, body = p.read_text().split("---", 2)
        meta = yaml.safe_load(front)
        sections = {int(n) for n in re.findall(r"^## §(\d+)", body, re.M)}
        out[meta["policy_id"]] = (p, meta, body, sections)
    return out


def test_pack_size_and_ids():
    pack = _load()
    assert len(pack) >= 30
    for pid, (path, meta, _, sections) in pack.items():
        assert path.stem == pid or pid.startswith("PUB-"), path
        assert meta["title"] and meta["version"]
        assert sections == set(range(1, len(sections) + 1)), f"{pid} sections not 1..n"


def test_cross_references_resolve():
    pack = _load()
    for pid, (_, _, body, _) in pack.items():
        for ref, sec in REF.findall(body):
            assert ref in pack, f"{pid} cites missing {ref}"
            if sec:
                assert int(sec) in pack[ref][3], f"{pid} cites missing {ref} §{sec}"


def test_applies_to_uses_known_labels():
    products, issues = set(TAXONOMY["eu_products"]), set(TAXONOMY["eu_issues"])
    for pid, (_, meta, _, _) in _load().items():
        applies = meta.get("applies_to")
        if not applies:
            continue
        for key, known in (("products", products), ("issues", issues)):
            val = applies[key]
            assert val == "all" or set(val) <= known, f"{pid} {key}: {set(val) - known}"


def test_every_issue_has_a_policy():
    issues = set(TAXONOMY["eu_issues"])
    covered = set()
    for _, meta, _, _ in _load().values():
        val = (meta.get("applies_to") or {}).get("issues")
        if isinstance(val, list):
            covered |= set(val)
    assert issues <= covered, issues - covered


def test_threshold_consistent_with_code():
    from resolveloop.policy.rules import APPROVAL_THRESHOLD_EUR

    body = _load()["FP-RM-01"][2]
    assert f"€{APPROVAL_THRESHOLD_EUR}" in body
