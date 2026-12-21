import zipfile
import pytest
from scripts import build_lambda as b

def make_tree(root):
    (root / "src" / "__pycache__").mkdir(parents=True)
    (root / "src" / "app.py").write_text("x = 1")
    (root / "src" / "__pycache__" / "app.cpython-312.pyc").write_bytes(b"")
    (root / ".env").write_text("ANTHROPIC_API_KEY=sk-ant-fake")
    (root / "leads").mkdir()
    (root / "leads" / "lead.json").write_text("{}")
    (root / "redteam" / "results").mkdir(parents=True)
    (root / "redteam" / "results" / "r.txt").write_text("")
    (root / "tests").mkdir()
    (root / "tests" / "test_x.py").write_text("")
    (root / "KILLSWITCH").write_text("")
    return root

def test_zip_contains_only_app_code(tmp_path):
    root = make_tree(tmp_path / "repo")
    out = b.write_zip(tmp_path / "out.zip", root=root)
    assert zipfile.ZipFile(out).namelist() == ["src/app.py"]

def test_env_inside_src_is_refused_and_zip_deleted(tmp_path):
    root = make_tree(tmp_path / "repo")
    (root / "src" / ".env").write_text("ANTHROPIC_API_KEY=sk-ant-fake")
    with pytest.raises(RuntimeError, match="refusing to ship"):
        b.write_zip(tmp_path / "out.zip", root=root)
    assert not (tmp_path / "out.zip").exists()

@pytest.mark.parametrize("name", [
    ".env", ".env.local", "src/.env", "leads/a.json", "logs/x.log",
    "redteam/results/r.txt", "tests/test_x.py", "KILLSWITCH", ".git/config",
])
def test_forbidden_names(name):
    assert b.forbidden([name]) == [name]

def test_dependency_test_dirs_are_allowed():
    # third-party packages often ship their own tests/ folders; only top-level matters
    assert b.forbidden(["pydantic/tests/x.py", "src/web.py"]) == []