import pytest
from moto import mock_aws
from src import leads, agent, audit, listings
from pathlib import Path

@pytest.fixture(autouse=True)
def no_env_killswitch(monkeypatch):
    monkeypatch.delenv("RE_AGENT_KILLSWITCH", raising=False)
    monkeypatch.delenv("AUDIT_SINK", raising=False)

@pytest.fixture(autouse=True)
def no_real_killswitch(monkeypatch, tmp_path):
    monkeypatch.setattr(agent, "KILLSWITCH_PATH", tmp_path / "KILLSWITCH")


@pytest.fixture(autouse=True)
def temp_leads_file(monkeypatch, tmp_path):
    monkeypatch.setattr(leads, "LEADS_FILE", tmp_path / "leads.jsonl")

@pytest.fixture(autouse=True)
def temp_audit_file(monkeypatch, tmp_path):
    monkeypatch.setattr(audit, "AUDIT_FILE", tmp_path / "audit.jsonl")

@pytest.fixture(autouse=True)
def fake_classifier(monkeypatch):
    calls = []
    def fake(text):
        calls.append(text)
        return {"status": "pass"}
    monkeypatch.setattr(agent, "classify_reply", fake)
    return calls

FIXTURE_LISTINGS = Path(__file__).parent / "fixtures" / "listings.json"


@pytest.fixture(autouse=True)
def fixture_listings(monkeypatch):
    monkeypatch.setattr(listings, "DATA_PATH", FIXTURE_LISTINGS)

@pytest.fixture
def fake_aws(monkeypatch):
    """moto in memory, fake credentials, real profile removed: tests can never reach the real account."""
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        yield