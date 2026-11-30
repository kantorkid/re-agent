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