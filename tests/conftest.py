import pytest, socket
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

@pytest.fixture(autouse=True)
def no_real_anthropic(monkeypatch):
    """No test may open a network connection, even if code bypasses make_client()."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr("src.config.load_dotenv", lambda: None)
    real_connect = socket.socket.connect

    def refuse(self, address, *a, **kw):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            raise RuntimeError(f"test attempted a real network connection to {address}")
        return real_connect(self, address, *a, **kw)

    monkeypatch.setattr(socket.socket, "connect", refuse)