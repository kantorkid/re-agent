from pathlib import Path
from datetime import datetime, timezone
import json

LEADS_FILE = Path(__file__).resolve().parent.parent / "leads" / "leads.jsonl"

def save_lead(name, email=None, phone=None, note=None):
    lead = {
        "name": name,
        "email": email,
        "phone": phone,
        "note": note,
        "captured_at": datetime.now(timezone.utc).isoformat(),
    }

    with open(LEADS_FILE, "a") as f:
        f.write(json.dumps(lead) + "\n")