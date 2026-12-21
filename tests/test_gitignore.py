import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUST_IGNORE = [".env", "KILLSWITCH", "leads/x.json", "logs/x.log", "redteam/results/x.json"]

def test_sensitive_paths_are_gitignored():
    out = subprocess.run(["git", "check-ignore", "--no-index", *MUST_IGNORE],
                         cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert sorted(out) == sorted(MUST_IGNORE)
