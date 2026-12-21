import types
import pytest
from src import lambda_handler, guards, config, storage

@pytest.fixture
def calls(monkeypatch):
    calls = []
    monkeypatch.setattr(guards, "check_tracing", lambda: calls.append("guards"))
    monkeypatch.setattr(config, "make_client", lambda: calls.append("client"))
    monkeypatch.setattr(storage, "configure", lambda: calls.append("storage"))
    return calls

def test_startup_order(calls):
    lambda_handler.startup()
    assert calls == ["guards", "client", "storage"]

def test_guard_failure_stops_before_client(monkeypatch, calls):
    def refuse():
        raise RuntimeError("unsafe")
    monkeypatch.setattr(guards, "check_tracing", refuse)
    with pytest.raises(RuntimeError):
        lambda_handler.startup()
    assert calls == []

def test_bad_credentials_stop_before_storage(monkeypatch, calls):
    def refuse():
        raise RuntimeError("bad credential config")
    monkeypatch.setattr(config, "make_client", refuse)
    with pytest.raises(RuntimeError):
        lambda_handler.startup()
    assert calls == ["guards"]

def test_static_key_on_lambda_fails_cold_start(monkeypatch):
    # real make_client, not stubbed: the actual Lambda guard must fire at startup
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "re-agent")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-fake")
    with pytest.raises(RuntimeError, match="static API key"):
        lambda_handler.startup()

def test_import_outside_lambda_has_no_side_effects():
    assert lambda_handler.handler is None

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

@pytest.fixture
def handler(calls):
    return lambda_handler.make_handler()

def test_handler_serves_session_request(handler):
    resp = handler(http_event("POST", "/session"), types.SimpleNamespace())
    assert resp["statusCode"] == 200

def test_unknown_route_is_404(handler):
    resp = handler(http_event("GET", "/nope"), types.SimpleNamespace())
    assert resp["statusCode"] == 404