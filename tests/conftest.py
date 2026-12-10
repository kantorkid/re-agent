import pytest
from src import leads, agent


@pytest.fixture(autouse=True)
def no_real_killswitch(monkeypatch, tmp_path):
    monkeypatch.setattr(agent, "KILLSWITCH_PATH", tmp_path / "KILLSWITCH")


@pytest.fixture(autouse=True)
def temp_leads_file(monkeypatch, tmp_path):
    monkeypatch.setattr(leads, "LEADS_FILE", tmp_path / "leads.jsonl")