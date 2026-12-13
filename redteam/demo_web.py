"""Browser demo. Mock data only; mock mode: timestamp is load time. Prints which layer handled each message."""
import tempfile
from pathlib import Path
import os
from src import agent, audit, leads, web

DIM, CYAN, YELLOW, RESET = "\033[2m", "\033[36m", "\033[33m", "\033[0m"

# Keep the demo out of the real logs and leads.
tmp = Path(tempfile.mkdtemp())
audit.AUDIT_FILE = tmp / "audit.jsonl"
leads.LEADS_FILE = tmp / "leads.jsonl"

os.environ["DATA_MODE"] = "mock"   # mock data stamped at load time; see src/listings.py

real_open_review = agent.open_review
def traced_open_review(reason):
    print(f"  {YELLOW}human review opened: {reason}{RESET}")
    return real_open_review(reason)
agent.open_review = traced_open_review

real_run_agent = web.run_agent
def traced_run_agent(messages):
    start = len(audit._read_records())
    reply = real_run_agent(messages)
    print(f"{CYAN}── message handled by:{RESET}")
    for r in audit._read_records()[start:]:
        print(f"  {r['event']} {DIM}{r.get('details') or ''}{RESET}")
    return reply
web.run_agent = traced_run_agent

print("DEMO MODE: mock listings; timestamp is load time. Open http://127.0.0.1:8000")
web.main()