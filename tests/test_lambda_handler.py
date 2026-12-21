import types
import pytest
from src import lambda_handler, guards, apikey, storage

def test_startup_order(monkeypatch):
    calls = []
    monkeypatch.setattr(guards, "check_tracing", lambda: calls.append("guards"))
    monkeypatch.setattr(apikey, "load_anthropic_key", lambda: calls.append("key"))
    monkeypatch.setattr(storage, "configure", lambda: calls.append("storage"))
    lambda_handler.startup()
    assert calls == ["guards", "key", "storage"]

def test_guard_failure_stops_before_secret(monkeypatch):
    calls = []
    def refuse():
        raise RuntimeError("unsafe")
    monkeypatch.setattr(guards, "check_tracing", refuse)
    monkeypatch.setattr(apikey, "load_anthropic_key", lambda: calls.append("key"))
    monkeypatch.setattr(storage, "configure", lambda: calls.append("storage"))
    with pytest.raises(RuntimeError):
        lambda_handler.startup()
    assert calls == []

def http_event(method, path):
    return {
        "version": "2.0", "routeKey": "$default", "rawPath": path, "rawQueryString": "",
        "headers": {"host": "example.com"}, "isBase64Encoded": False,
        "requestContext": {
            "http": {"method": method, "path": path, "sourceIp": "203.0.113.5", "protocol": "HTTP/1.1"},
            "accountId": "000000000000", "apiId": "test", "domainName": "example.com",
            "stage": "$default", "requestId": "test", "time": "", "timeEpoch": 0,
        },
    }

def test_handler_serves_session_request():
    resp = lambda_handler.handler(http_event("POST", "/session"), types.SimpleNamespace())
    assert resp["statusCode"] == 200

def test_unknown_route_is_404():
    resp = lambda_handler.handler(http_event("GET", "/nope"), types.SimpleNamespace())
    assert resp["statusCode"] == 404
