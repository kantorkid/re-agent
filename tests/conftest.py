import pytest
from src import leads

@pytest.fixture(autouse=True)
def temp_leads_file(monkeypatch, tmp_path):
    monkeypatch.setattr(leads, "LEADS_FILE", tmp_path / "leads.jsonl")