import json
import pytest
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

def test_stdout_sink_prints_one_json_line(monkeypatch, capsys):
    monkeypatch.setenv("AUDIT_SINK", "stdout")
    audit.log_event("reply", turns=2)
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["event"] == "reply" and record["details"] == {"turns": 2}

def test_stdout_sink_writes_no_file(monkeypatch, capsys):
    monkeypatch.setenv("AUDIT_SINK", "stdout")
    audit.log_event("reply", turns=1)
    assert not audit.AUDIT_FILE.exists()

def test_stdout_records_chain_within_instance(monkeypatch, capsys):
    monkeypatch.setenv("AUDIT_SINK", "stdout")
    monkeypatch.setattr(audit, "_stdout_prev", audit.GENESIS, raising=False)
    a = audit.log_event("tool_call", tool="search_tool")
    b = audit.log_event("reply", turns=2)
    assert a["prev_hash"] == audit.GENESIS
    assert b["prev_hash"] == a["hash"]
    assert a["instance"] == b["instance"]

def test_unknown_sink_fails_closed(monkeypatch):
    monkeypatch.setenv("AUDIT_SINK", "stdut")
    with pytest.raises(ValueError):
        audit.log_event("reply", turns=1)