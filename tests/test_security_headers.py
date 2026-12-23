"""Every response carries headers that stop other sites from framing the agent
(clickjacking) and stop browsers from guessing content types.
The homepage embeds /agent in a same-origin iframe, so 'self' must stay allowed."""
import pytest
from fastapi.testclient import TestClient

from src import web
from src.origin_secret import ARN_ENV, PLAIN_ENV, reset_cache


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv(ARN_ENV, raising=False)
    monkeypatch.delenv(PLAIN_ENV, raising=False)
    reset_cache()
    yield TestClient(web.app)
    reset_cache()


def assert_only_self_may_frame(r):
    csp = r.headers.get("content-security-policy", "")
    assert "frame-ancestors 'self'" in csp
    assert "*" not in csp
    assert r.headers.get("x-frame-options") == "SAMEORIGIN"


def test_chat_page_can_only_be_framed_by_this_site(client):
    r = client.get("/")
    assert r.status_code == 200
    assert_only_self_may_frame(r)


def test_json_endpoints_carry_the_same_headers(client):
    r = client.post("/session")
    assert r.status_code == 200
    assert_only_self_may_frame(r)


def test_requests_rejected_by_the_origin_check_still_carry_headers(client, monkeypatch):
    monkeypatch.setenv(PLAIN_ENV, "x" * 32)
    reset_cache()
    r = client.post("/session")  # no origin header
    assert r.status_code == 403
    assert_only_self_may_frame(r)


def test_nosniff_and_referrer_policy(client):
    r = client.get("/")
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
