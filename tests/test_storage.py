import pytest
from langgraph_checkpoint_aws import DynamoDBSaver
from src import storage, web, leads, review
from src.sessions import MemorySessionStore, DynamoSessionStore
from src.ratelimit import MemoryRateLimiter, DynamoRateLimiter
from src.leads import FileLeadStore, DynamoLeadStore

TABLES = {"SESSIONS_TABLE": "re-agent-sessions", "RATELIMIT_TABLE": "re-agent-ratelimits",
          "LEADS_TABLE": "re-agent-leads", "REVIEWS_TABLE": "re-agent-reviews"}

@pytest.fixture(autouse=True)
def restore_globals(monkeypatch):
    # Register current values so monkeypatch puts them back after configure() swaps them.
    for mod, name in [(web, "STORE"), (web, "LIMITER"), (leads, "STORE"), (review, "REVIEW")]:
        monkeypatch.setattr(mod, name, getattr(mod, name))
    monkeypatch.delenv("STORAGE", raising=False)
    for k in TABLES:
        monkeypatch.delenv(k, raising=False)

def set_dynamo_env(monkeypatch):
    monkeypatch.setenv("STORAGE", "dynamo")
    for k, v in TABLES.items():
        monkeypatch.setenv(k, v)

def test_default_is_local():
    assert storage.configure() == "memory"
    assert isinstance(web.STORE, MemorySessionStore)
    assert isinstance(web.LIMITER, MemoryRateLimiter)
    assert isinstance(leads.STORE, FileLeadStore)

def test_dynamo_wires_all_four(fake_aws, monkeypatch):
    set_dynamo_env(monkeypatch)
    assert storage.configure() == "dynamo"
    assert isinstance(web.STORE, DynamoSessionStore)
    assert isinstance(web.LIMITER, DynamoRateLimiter)
    assert isinstance(leads.STORE, DynamoLeadStore)
    assert isinstance(review.REVIEW.checkpointer, DynamoDBSaver)

@pytest.mark.parametrize("missing", list(TABLES))
def test_missing_table_fails_closed(fake_aws, monkeypatch, missing):
    set_dynamo_env(monkeypatch)
    monkeypatch.delenv(missing)
    with pytest.raises(ValueError, match=missing):
        storage.configure()
    assert isinstance(web.STORE, MemorySessionStore)   # nothing half-wired

def test_unknown_storage_fails_closed(monkeypatch):
    monkeypatch.setenv("STORAGE", "dynamodb")   # plausible typo
    with pytest.raises(ValueError):
        storage.configure()