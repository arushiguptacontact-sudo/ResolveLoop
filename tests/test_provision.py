from urllib.parse import parse_qs, urlparse

from resolveloop.db.provision import app_urls


def test_app_urls_keep_host_and_tls_and_quote_passwords():
    admin = ("postgresql://neondb_owner:x@ep-cool-1.eu-central-1.aws.neon.tech/neondb"
             "?sslmode=require&channel_binding=require")
    owner, ro = app_urls(admin, "p/w+1", "r:o")
    o, r = urlparse(owner), urlparse(ro)
    assert o.username == "resolveloop" and o.path == "/resolveloop"
    assert o.hostname == "ep-cool-1.eu-central-1.aws.neon.tech"
    assert r.username == "resolveloop_ro"
    assert "%2F" in owner and "%3A" in ro  # special characters are quoted
    q = parse_qs(o.query)
    assert q["sslmode"] == ["require"] and "channel_binding" not in q


def test_app_urls_default_to_tls():
    owner, _ = app_urls("postgresql://admin:x@db.example.com:5432/postgres", "a", "b")
    assert "sslmode=require" in owner and "db.example.com:5432" in owner


def test_app_urls_use_neons_direct_host_not_the_pooler():
    pooled = "postgresql://o:x@ep-a-1-pooler.eu-central-1.aws.neon.tech/neondb"
    owner, ro = app_urls(pooled, "a", "b")
    assert "-pooler" not in owner and "-pooler" not in ro
    assert "ep-a-1.eu-central-1.aws.neon.tech" in owner
