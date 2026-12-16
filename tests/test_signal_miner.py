from datetime import date

import pytest

from signal_miner import matrix
from signal_miner.feeds import amazon_jobs, greenhouse, lever, nvidia_manual
from signal_miner.feeds.common import (
    FeedSchemaError,
    country_from_location,
    html_to_text,
    is_fde_title,
)
from signal_miner.feeds.rss import Post
from signal_miner.models import EnrichedListing, ListingCapabilities


@pytest.mark.parametrize(
    "title,expected",
    [
        ("AI Forward Deployed Engineer - Germany", True),
        ("Forward-Deployed Engineer", True),
        ("AI Engineer - FDE (Forward Deployed Engineer)", True),
        ("Support Engineer III", False),
        ("Solutions Architect", False),
    ],
)
def test_is_fde_title(title, expected):
    assert is_fde_title(title) is expected


@pytest.mark.parametrize(
    "loc,code",
    [
        ("London, United Kingdom", "GB"),
        ("Munich, Germany", "DE"),
        ("Amsterdam, Netherlands", "NL"),
        ("Dublin, Ireland", "IE"),
        ("Maryland; Virginia; Washington, D.C.", "US"),
        ("Seoul, South Korea", "KR"),
        ("Atlantis", "??"),
    ],
)
def test_country_from_location(loc, code):
    assert country_from_location(loc) == code


def test_html_to_text_double_escaped():
    assert html_to_text("&lt;p&gt;Hello&amp;amp;bye&lt;/p&gt;") == "Hello&bye"


def test_greenhouse_parse():
    payload = {"jobs": [{
        "id": 1, "title": " AI Forward Deployed Engineer - Germany",
        "location": {"name": "Munich, Germany"},
        "absolute_url": "https://example.com/1",
        "first_published": "2026-09-16T09:11:57-04:00",
        "content": "&lt;p&gt;Build RAG and Text2SQL&lt;/p&gt;",
    }]}
    [job] = greenhouse.parse(payload, "Databricks")
    assert job.title == "AI Forward Deployed Engineer - Germany"
    assert job.country == "DE" and job.in_target_country
    assert job.posted == date(2026, 9, 16)
    assert "Text2SQL" in job.description


def test_greenhouse_schema_change_fails_loudly():
    with pytest.raises(FeedSchemaError):
        greenhouse.parse({"postings": []}, "Databricks")


def test_lever_parse():
    payload = [{
        "id": "abc", "text": "Forward Deployed AI Engineer",
        "categories": {"location": "London, United Kingdom"}, "country": "GB",
        "hostedUrl": "https://jobs.lever.co/x/abc", "createdAt": 1786469891368,
        "descriptionPlain": "Deploy AI", "lists": [{"text": "You'll", "content": "<li>ship</li>"}],
    }]
    [job] = lever.parse(payload, "Palantir")
    assert job.country == "GB" and job.company == "Palantir"
    assert "Deploy AI" in job.description


def test_amazon_parse_and_schema_guard():
    payload = {"hits": 1, "jobs": [{
        "id_icims": "123", "title": "Forward Deployed Engineer",
        "normalized_location": "London, England, GBR", "country_code": "GBR",
        "job_path": "/en/jobs/123", "posted_date": "December 15, 2026",
        "description": "Guardrails and evals", "basic_qualifications": "Python",
    }]}
    [job] = amazon_jobs.parse(amazon_jobs._validate(payload))
    assert job.country == "GB" and job.posted == date(2026, 12, 15)
    assert job.url == "https://www.amazon.jobs/en/jobs/123"
    with pytest.raises(FeedSchemaError):
        amazon_jobs._validate({"hits": 1, "results": []})


def test_nvidia_manual(tmp_path):
    (tmp_path / "sa.md").write_text(
        "---\nid: JR1\ntitle: Solutions Architect, AI Governance\n"
        "location: Munich, Germany\nurl: https://example.com\nposted: 2026-11-20\n---\n"
        "NeMo Guardrails, NIM, EU AI Act\n"
    )
    (tmp_path / "bad.md").write_text("no front matter")
    with pytest.raises(FeedSchemaError):
        nvidia_manual.pull(tmp_path)
    (tmp_path / "bad.md").unlink()
    [job] = nvidia_manual.pull(tmp_path)
    assert job.country == "DE" and job.posted == date(2026, 11, 20)


def _enriched(company, location, country, desc, agentic=True, evals=True):
    from signal_miner.models import Listing

    job = Listing(source="greenhouse", company=company, external_id=desc[:5], title="AI FDE",
                location=location, country=country, url="u", description=desc)
    caps = ListingCapabilities(role_family="AI FDE", products=["MLflow"],
                               skills=["RAG", "evaluation"],
                               eval_requirements=["design evals"] if evals else [],
                               agentic=agentic)
    return EnrichedListing(listing=job, capabilities=caps)


def test_matrix_and_markdown():
    fde = [
        _enriched("Databricks", "London, United Kingdom", "GB", "RAG evals agents"),
        _enriched("Databricks", "Tokyo, Japan", "JP", "Text2SQL", agentic=False, evals=False),
    ]
    rows = matrix.build(fde, {"Databricks": 800})
    [r] = rows
    assert r.fde == 2 and r.total_jobs == 800 and r.target["London"] == 1
    assert r.agentic == 1 and r.with_evals == 1
    md = matrix.evidence_markdown(rows, [Post(company="AWS", title="Evals", url="u",
                                              published=date(2026, 12, 1), loop_signal=True)],
                                  "2026-12-17")
    assert "| Databricks | 2 of 800 open jobs | 1: London 1 |" in md
    assert "Evals" in md


def test_keyword_tags():
    tags = matrix.keyword_tags("Build retrieval-augmented agents, Text-to-SQL, LoRA, CI/CD, MCP")
    assert {"RAG", "agents", "Text2SQL", "fine-tuning", "CI/CD", "MCP"} <= tags


def test_strip_boilerplate_removes_repeated_company_paragraph():
    from signal_miner.clean import strip_boilerplate
    from signal_miner.models import Listing

    about = "About Databricks: a unified platform including Agent Bricks, Lakebase and more."
    jobs = [
        Listing(source="greenhouse", company="Databricks", external_id=str(i), title="AI FDE",
                location="London, United Kingdom", country="GB", url="u",
                description=f"Requirement {i}: build RAG pipelines for customers\n{about}")
        for i in range(6)
    ]
    cleaned = strip_boilerplate(jobs)
    assert all(about not in j.description for j in cleaned)
    assert all("build RAG pipelines" in j.description for j in cleaned)
    assert "agents" not in matrix.keyword_tags(cleaned[0].description)
