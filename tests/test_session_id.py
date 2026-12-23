"""Malformed session IDs are refused before the session store is touched (no DynamoDB 500s)."""
import pytest
from fastapi.testclient import TestClient

from src import web
from src.ratelimit import MemoryRateLimiter
from src.sessions import MemorySessionStore


class SpyStore(MemorySessionStore):
    def __init__(self):
        super().__init__()
        self.gets = []

    def get(self, sid):
        self.gets.append(sid)
        return super().get(sid)


@pytest.fixture
def setup(monkeypatch):
    for name in ("ORIGIN_VERIFY_SECRET", "ORIGIN_VERIFY_SECRET_ARN"):
        monkeypatch.delenv(name, raising=False)
    store = SpyStore()
    monkeypatch.setattr(web, "STORE", store)
    monkeypatch.setattr(web, "LIMITER", MemoryRateLimiter())
    monkeypatch.setattr(web, "SESSIONS_PER_HOUR", 1000)
    monkeypatch.setattr(web, "CHATS_PER_MINUTE", 1000)
    calls = []
    monkeypatch.setattr(web, "run_turn", lambda m: calls.append(1) or {"reply": "ok", "approved": True})
    return TestClient(web.app), store, calls


@pytest.mark.parametrize("sid", ["", " ", "made-up", "../../etc/passwd", "' OR 1=1 --",
                                 "8788D99B-1234-4ABC-8DEF-0123456789AB", "8788d99b12344abc8def0123456789ab"])
def test_malformed_id_is_unknown_without_touching_store(setup, sid):
    client, store, calls = setup
    r = client.post("/chat", json={"session_id": sid, "message": "hi"})
    assert r.status_code == 404
    assert store.gets == [] and calls == []


def test_oversized_id_rejected_by_model(setup):
    client, store, calls = setup
    r = client.post("/chat", json={"session_id": "a" * 65, "message": "hi"})
    assert r.status_code == 422
    assert store.gets == [] and calls == []


def test_well_formed_unknown_id_checks_store(setup):
    client, store, calls = setup
    sid = "8788d99b-1234-4abc-8def-0123456789ab"
    r = client.post("/chat", json={"session_id": sid, "message": "hi"})
    assert r.status_code == 404
    assert store.gets == [sid] and calls == []


def test_real_session_still_works(setup):
    client, store, calls = setup
    sid = client.post("/session").json()["session_id"]
    assert client.post("/chat", json={"session_id": sid, "message": "hi"}).status_code == 200
    assert calls == [1]
