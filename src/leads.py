"""Lead storage. Write-only by design: no store has a method to read leads back.
File store for local runs; a DynamoDB store (PutItem only) will back the Lambda deploy."""
from pathlib import Path
from datetime import datetime, timezone
import json
import uuid

LEADS_FILE = Path(__file__).resolve().parent.parent / "leads" / "leads.jsonl"


class FileLeadStore:
    def put(self, lead):
        LEADS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LEADS_FILE, "a") as f:
            f.write(json.dumps(lead) + "\n")


STORE = FileLeadStore()


def save_lead(name, email=None, phone=None, note=None):
    lead = {
        "lead_id": str(uuid.uuid4()),
        "name": name,
        "email": email,
        "phone": phone,
        "note": note,
        "captured_at": datetime.now(timezone.utc).isoformat(),
    }
    STORE.put(lead)