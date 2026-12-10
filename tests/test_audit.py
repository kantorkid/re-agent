import json
from src import audit

def test_first_entry_links_to_genesis():
    record = audit.log_event("test_event", category="valuation")
    assert record["prev_hash"] == audit.GENESIS
    assert record["algorithm"] == "sha256"

def test_entries_chain_and_verify():
    first = audit.log_event("one")
    second = audit.log_event("two")
    assert second["prev_hash"] == first["hash"]
    assert audit.verify_chain() is True

def test_edited_entry_breaks_chain():
    audit.log_event("prescreen_escalate", category="fair housing")
    audit.log_event("reply")
    lines = audit.AUDIT_FILE.read_text().splitlines()
    first = json.loads(lines[0])
    first["details"]["category"] = "none"
    lines[0] = json.dumps(first)
    audit.AUDIT_FILE.write_text("\n".join(lines) + "\n")
    assert audit.verify_chain() is False

def test_deleted_entry_breaks_chain():
    audit.log_event("one")
    audit.log_event("two")
    audit.log_event("three")
    lines = audit.AUDIT_FILE.read_text().splitlines()
    del lines[1]
    audit.AUDIT_FILE.write_text("\n".join(lines) + "\n")
    assert audit.verify_chain() is False