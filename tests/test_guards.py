import pytest
from src import guards, listings

@pytest.fixture(autouse=True)
def no_tracing(monkeypatch):
    for k in guards.TRACING_ENVS:
        monkeypatch.delenv(k, raising=False)

def live(monkeypatch):
    monkeypatch.setattr(listings, "data_mode", lambda: "live")

def mock(monkeypatch):
    monkeypatch.setattr(listings, "data_mode", lambda: "mock")

def test_no_tracing_allows_live_data(monkeypatch):
    live(monkeypatch)
    guards.check_tracing()   # must not raise

@pytest.mark.parametrize("env", ["LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2"])
def test_tracing_with_live_data_refused(monkeypatch, env):
    live(monkeypatch)
    monkeypatch.setenv(env, "true")
    with pytest.raises(RuntimeError):
        guards.check_tracing()

def test_tracing_with_mock_data_allowed(monkeypatch):
    mock(monkeypatch)
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    guards.check_tracing()

def test_unrecognized_value_counts_as_on(monkeypatch):
    live(monkeypatch)
    monkeypatch.setenv("LANGSMITH_TRACING", "enabled")   # fail closed, like the kill switch
    with pytest.raises(RuntimeError):
        guards.check_tracing()