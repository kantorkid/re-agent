"""Origin secret from Secrets Manager: ARN wins, cached, and a failed read rejects every request."""
import logging

import boto3
import pytest
from fastapi.testclient import TestClient

from src import origin_secret as osec
from src import web
from src.ratelimit import MemoryRateLimiter

VALUE = "test-origin-secret-not-real"
OK_HEADERS = {"x-origin-verify": VALUE, "x-viewer-ip": "198.51.100.7"}


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    monkeypatch.delenv(osec.PLAIN_ENV, raising=False)
    monkeypatch.delenv(osec.ARN_ENV, raising=False)
    monkeypatch.setattr(web, "LIMITER", MemoryRateLimiter())
    osec.reset_cache()
    yield
    osec.reset_cache()


def make_secret(value=VALUE):
    return boto3.client("secretsmanager").create_secret(Name="re-agent/origin-verify", SecretString=value)["ARN"]


def test_no_arn_uses_plain_env(monkeypatch):
    monkeypatch.setenv(osec.PLAIN_ENV, VALUE)
    assert osec.origin_secret() == VALUE


def test_nothing_set_is_local_mode():
    assert osec.origin_secret() == ""


def test_arn_reads_secrets_manager_and_wins_over_plain_env(fake_aws, monkeypatch):
    monkeypatch.setenv(osec.ARN_ENV, make_secret())
    monkeypatch.setenv(osec.PLAIN_ENV, "old-plain-value")
    assert osec.origin_secret() == VALUE


def test_trailing_newline_is_stripped(fake_aws, monkeypatch):
    monkeypatch.setenv(osec.ARN_ENV, make_secret(VALUE + "\n"))
    assert osec.origin_secret() == VALUE


def test_secret_is_cached(monkeypatch):
    calls = []
    monkeypatch.setattr(osec, "_fetch", lambda arn: calls.append(arn) or VALUE)
    monkeypatch.setenv(osec.ARN_ENV, "arn:aws:secretsmanager:us-east-1:000000000000:secret:x")
    assert osec.origin_secret() == osec.origin_secret() == VALUE
    assert len(calls) == 1


def test_failed_read_rejects_every_request(fake_aws, monkeypatch):
    monkeypatch.setenv(osec.ARN_ENV, "arn:aws:secretsmanager:us-east-1:000000000000:secret:missing")
    client = TestClient(web.app)
    assert client.post("/session").status_code == 403                      # not local mode
    assert client.post("/session", headers=OK_HEADERS).status_code == 403  # nothing matches


def test_failure_is_retried_after_the_wait(monkeypatch):
    results = iter([RuntimeError("down"), VALUE])

    def flaky(arn):
        r = next(results)
        if isinstance(r, Exception):
            raise r
        return r

    clock = [1000.0]
    monkeypatch.setattr(osec, "_fetch", flaky)
    monkeypatch.setenv(osec.ARN_ENV, "arn:aws:secretsmanager:us-east-1:000000000000:secret:x")
    assert osec.origin_secret(now=lambda: clock[0]) == osec.UNAVAILABLE
    clock[0] += osec.RETRY_AFTER - 1
    assert osec.origin_secret(now=lambda: clock[0]) == osec.UNAVAILABLE   # still waiting, no new call
    clock[0] += 2
    assert osec.origin_secret(now=lambda: clock[0]) == VALUE


def test_working_secret_lets_cloudfront_requests_through(fake_aws, monkeypatch):
    monkeypatch.setenv(osec.ARN_ENV, make_secret())
    assert TestClient(web.app).post("/session", headers=OK_HEADERS).status_code == 200


def test_secret_value_never_logged(fake_aws, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG, logger="src.origin_secret")   # botocore DEBUG logs raw responses; never run DEBUG in prod
    monkeypatch.setenv(osec.ARN_ENV, make_secret())
    osec.origin_secret()
    monkeypatch.setenv(osec.ARN_ENV, "arn:aws:secretsmanager:us-east-1:000000000000:secret:missing")
    osec.origin_secret()
    assert VALUE not in caplog.text
