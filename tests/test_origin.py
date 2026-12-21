import pytest
from fastapi.testclient import TestClient
from src import web
from src.ratelimit import MemoryRateLimiter

SECRET = "test-origin-secret-not-real"

@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.delenv("ORIGIN_VERIFY_SECRET", raising=False)
    monkeypatch.setattr(web, "LIMITER", MemoryRateLimiter())

@pytest.fixture
def client():
    return TestClient(web.app)

def via_cloudfront(ip):
    return {"x-origin-verify": SECRET, "x-viewer-ip": ip}

def test_local_mode_works_without_headers(client):
    assert client.post("/session").status_code == 200

def test_missing_origin_secret_rejected(client, monkeypatch):
    monkeypatch.setenv("ORIGIN_VERIFY_SECRET", SECRET)
    assert client.post("/session").status_code == 403

def test_wrong_origin_secret_rejected(client, monkeypatch):
    monkeypatch.setenv("ORIGIN_VERIFY_SECRET", SECRET)
    headers = {"x-origin-verify": "guess", "x-viewer-ip": "198.51.100.7"}
    assert client.post("/session", headers=headers).status_code == 403

def test_missing_viewer_address_rejected(client, monkeypatch):
    monkeypatch.setenv("ORIGIN_VERIFY_SECRET", SECRET)
    assert client.post("/session", headers={"x-origin-verify": SECRET}).status_code == 403

def test_each_viewer_gets_own_bucket(client, monkeypatch):
    monkeypatch.setenv("ORIGIN_VERIFY_SECRET", SECRET)
    for _ in range(web.SESSIONS_PER_HOUR):
        assert client.post("/session", headers=via_cloudfront("198.51.100.7")).status_code == 200
    assert client.post("/session", headers=via_cloudfront("198.51.100.7")).status_code == 429
    assert client.post("/session", headers=via_cloudfront("198.51.100.8")).status_code == 200

def test_viewer_header_ignored_without_secret(client):
    # Local mode: a spoofed header must not give a fresh bucket per request.
    for i in range(web.SESSIONS_PER_HOUR):
        client.post("/session", headers={"x-viewer-ip": f"198.51.100.{i}"})
    r = client.post("/session", headers={"x-viewer-ip": "198.51.100.99"})
    assert r.status_code == 429

def test_ipv6_viewer_address():
    assert web.viewer_ip("2001:db8::1") == "2001:db8::1"

import pytest

@pytest.mark.parametrize("raw", ["", "not-an-ip", "198.51.100.7:443",
                                 "198.51.100.7, 203.0.113.9", "999.1.1.1"])
def test_viewer_ip_rejects_anything_but_one_ip(raw):
    # The edge function writes exactly one IP. Anything else means the header
    # didn't come from it, so treat it as missing (middleware -> 403).
    assert web.viewer_ip(raw) == ""

def test_viewer_ip_normalizes():
    assert web.viewer_ip(" 198.51.100.7 ") == "198.51.100.7"
