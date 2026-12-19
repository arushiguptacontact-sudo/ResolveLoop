from resolveloop.datasets.cfpb import (
    Complaint,
    Taxonomy,
    iter_complaints,
    localise,
    scrub,
    split_holdout,
    stratified_sample,
)

NARR = "I was charged {$250.00} twice for the same purchase and the bank refused to help. " * 4


def _row(**kw):
    row = {"Complaint ID": "1", "Date received": "2026-03-01", "Product": "Credit card",
           "Sub-product": "General-purpose credit card or charge card",
           "Issue": "Problem with a purchase shown on your statement",
           "Sub-issue": "Credit card company isn't resolving a dispute about a purchase on your "
                        "statement",
           "Consumer complaint narrative": NARR,
           "Company response to consumer": "Closed with explanation", "Timely response?": "Yes"}
    row.update(kw)
    return row


def test_taxonomy_maps_and_excludes():
    tax = Taxonomy()
    assert tax.map_row(_row()) == ("credit_card", "purchase_dispute")
    assert tax.map_row(_row(Product="Checking or savings account", **{
        "Sub-product": "Checking account", "Issue": "Managing an account",
        "Sub-issue": "Problem using a debit or ATM card"})) == ("current_account", "card_problem")
    # US-shaped products and credit-report issues are excluded
    assert tax.map_row(_row(Product="Mortgage")) is None
    assert tax.map_row(_row(Issue="Incorrect information on your report", **{"Sub-issue": ""})) \
        is None
    assert tax.map_row(_row(Product="Money transfer, virtual currency, or money service",
                            **{"Sub-product": "Virtual currency", "Issue": "Fraud or scam"})) \
        is None


def test_scrub_and_localise():
    s = scrub("mail me at jo@example.com or 555-123-4567, card 4111111111111111, see https://x.y")
    assert "[EMAIL]" in s and "[PHONE]" in s and "[NUMBER]" in s and "[URL]" in s
    assert "example.com" not in s
    assert localise("refund of {$1,200.50} and $30") == "refund of €1,200.50 and €30"


def test_iter_complaints_filters_and_dedupes():
    rows = [_row(), _row(**{"Complaint ID": "2"}),  # duplicate text
            _row(**{"Complaint ID": "3", "Consumer complaint narrative": "too short"})]
    out = list(iter_complaints(Taxonomy(), rows))
    assert [c.complaint_id for c in out] == ["1"]
    assert "€250.00" in out[0].narrative and "$" not in out[0].narrative


def _c(i, product, issue):
    return Complaint(complaint_id=str(i), date_received="", product_eu=product, issue_eu=issue,
                     cfpb_product="", cfpb_sub_product="", cfpb_issue="", cfpb_sub_issue="",
                     company_response="", timely="")


def test_stratified_sample_is_balanced_and_deterministic():
    pool = [_c(i, "a", "big") for i in range(100)] + [_c(100 + i, "a", "rare") for i in range(3)]
    pool += [_c(200 + i, "b", "x") for i in range(50)]
    s1 = stratified_sample(pool, per_product=10, seed=1)
    s2 = stratified_sample(pool, per_product=10, seed=1)
    assert [c.complaint_id for c in s1] == [c.complaint_id for c in s2]
    by = {p: [c for c in s1 if c.product_eu == p] for p in ("a", "b")}
    assert len(by["a"]) == 10 and len(by["b"]) == 10
    assert sum(c.issue_eu == "rare" for c in by["a"]) >= 2  # floor keeps rare issues


def test_holdout_split_is_stratified():
    golden = [_c(i, p, "x") for p in ("a", "b") for i in range(p == "b" and 100 or 0,
                                                                (p == "b" and 100 or 0) + 10)]
    split = split_holdout(golden, 0.2, seed=3)
    for p in ("a", "b"):
        ids = [c.complaint_id for c in golden if c.product_eu == p]
        assert sum(split[i] == "holdout" for i in ids) == 2


def test_rebrand_replaces_real_firms_with_ferrow():
    from resolveloop.datasets.cfpb import rebrand

    out = rebrand("Wells Fargo Bank closed it, then Capital One's agent and PayPal sent a Zelle")
    assert "Wells" not in out and "Capital One" not in out and "PayPal" not in out
    assert out.startswith("Ferrow Bank closed it") and "instant transfer" in out
    assert "Ferrow Pay" in out  # payment apps keep a wallet cue
    assert "Ferrow Bank Bank" not in out
    assert rebrand("I discovered the charge") == "I discovered the charge"  # no false hits


def test_rebrand_is_case_sensitive_for_ordinary_words():
    from resolveloop.datasets.cfpb import rebrand

    assert rebrand("I had to chase them for weeks") == "I had to chase them for weeks"
    assert rebrand("CHASE froze it") == "Ferrow Bank froze it"


def test_rebrand_uses_the_respondent_name_as_a_safety_net():
    from resolveloop.datasets.cfpb import rebrand

    assert rebrand("I banked with CitiBanks; Citibank's staff", "CITIBANK, N.A.") == \
        "I banked with Ferrow Bank; Ferrow Bank's staff"
    assert rebrand("Sofi Bank restricted my account", "SoFi Bank, National Association") == \
        "Ferrow Bank restricted my account"
    assert rebrand("TD bank fraud team", "TD BANK US HOLDING COMPANY") == "Ferrow Bank fraud team"
    assert rebrand("I contacted MoneyGram", "MoneyGram International") == \
        "I contacted Ferrow Pay"  # money-transfer services keep the wallet cue
    # generic first words need the second word, and lowercase words are never touched
    assert rebrand("an American citizen", "AMERICAN EXPRESS COMPANY") == "an American citizen"
    assert rebrand("American Express sent it", "AMERICAN EXPRESS COMPANY") == \
        "Ferrow Bank sent it"
    assert rebrand("my Marcus by Goldman Sachs account", "GOLDMAN SACHS BANK USA") == \
        "my Ferrow Bank account"
    assert rebrand("I called Marcus; Marcus/Goldman Sachs held it", "GOLDMAN SACHS BANK USA") == \
        "I called Ferrow Bank; Ferrow Bank held it"
    assert rebrand("my friend Marcus", "CITIBANK, N.A.") == "my friend Marcus"
    assert rebrand("chase it up with Chase", "JPMORGAN CHASE & CO.") == \
        "chase it up with Ferrow Bank"
