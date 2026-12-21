import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQS = ROOT / "requirements-lambda.txt"
DEV_ONLY = {"pytest", "moto", "uvicorn", "iniconfig", "pluggy", "pygments", "click"}
DIST = {"dotenv": "python-dotenv", "langgraph_checkpoint_aws": "langgraph-checkpoint-aws", "botocore": "boto3"}
TOP_IMPORT = re.compile(r"^(?:from|import) ([A-Za-z_][A-Za-z0-9_]*)", re.M)  # unindented = runs at import

def pinned():
    out = {}
    for line in REQS.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, sep, ver = line.partition("==")
        assert sep and ver, f"unpinned: {line}"
        out[name.lower()] = ver
    return out

def third_party_imports():
    names = set()
    for p in (ROOT / "src").rglob("*.py"):
        names |= set(TOP_IMPORT.findall(p.read_text()))
    return {n for n in names if n not in sys.stdlib_module_names and n != "src"}

def test_every_requirement_is_pinned():
    pinned()

def test_no_dev_tools_in_lambda_requirements():
    assert DEV_ONLY.isdisjoint(pinned())

def test_src_has_no_module_level_dev_imports():
    assert third_party_imports() & DEV_ONLY == set()

def test_every_src_import_is_shipped():
    reqs = pinned()
    missing = sorted(n for n in third_party_imports()
                     if DIST.get(n, n).lower().replace("_", "-") not in reqs)
    assert missing == []