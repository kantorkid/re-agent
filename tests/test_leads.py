import json
from src import leads, tools

def test_capture_lead_writes_one_line_for_valid_lead():
    tools.capture_lead("Jake", email="jake@test.com")
    lines = leads.LEADS_FILE.read_text().splitlines()
    assert len(lines) == 1
    saved = json.loads(lines[0])
    assert saved["name"] == "Jake"

def test_capture_lead_writes_nothing_for_invalid_lead():
    tools.capture_lead("Jake", email="jaketest.com")
    assert not leads.LEADS_FILE.exists()

class FakeLeadStore:
    def __init__(self):
        self.seen = []
    def put(self, lead):
        self.seen.append(lead)

def test_save_lead_goes_through_store(monkeypatch):
    store = FakeLeadStore()
    monkeypatch.setattr(leads, "STORE", store)
    leads.save_lead("Test Buyer", email="test@example.com")
    assert len(store.seen) == 1
    assert store.seen[0]["email"] == "test@example.com"
    assert "captured_at" in store.seen[0] and "lead_id" in store.seen[0]

def test_lead_ids_are_unique(monkeypatch):
    store = FakeLeadStore()
    monkeypatch.setattr(leads, "STORE", store)
    leads.save_lead("Buyer One", email="one@example.com")
    leads.save_lead("Buyer Two", email="two@example.com")
    assert store.seen[0]["lead_id"] != store.seen[1]["lead_id"]

def test_lead_store_is_write_only():
    public = [m for m in dir(leads.FileLeadStore) if not m.startswith("_")]
    assert public == ["put"]