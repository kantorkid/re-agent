import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

AUDIT_FILE = Path(__file__).resolve().parent.parent / "logs" / "audit.jsonl"
HASH_ALGORITHM = "sha256"
GENESIS = "0" * 64

def _hash(record):
    body = {k: v for k, v in record.items() if k != "hash"}
    data = json.dumps(body, sort_keys=True).encode()
    return hashlib.new(record["algorithm"], data).hexdigest()

def _read_records():
    if not AUDIT_FILE.exists():
        return []
    return [json.loads(line) for line in AUDIT_FILE.read_text().splitlines() if line.strip()]

def log_event(event, **details):
    records = _read_records()
    prev = records[-1]["hash"] if records else GENESIS
    record = {
        "time": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "details": details,
        "algorithm": HASH_ALGORITHM,
        "prev_hash": prev,
    }
    record["hash"] = _hash(record)
    AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with AUDIT_FILE.open("a") as f:
        f.write(json.dumps(record) + "\n")
    return record

def verify_chain():
    prev = GENESIS
    for record in _read_records():
        if record["prev_hash"] != prev:
            return False
        if _hash(record) != record["hash"]:
            return False
        prev = record["hash"]
    return True