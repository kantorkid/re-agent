"""Build the Lambda deploy zip from an allowlist. Secrets and real data never ship;
the only data file is the mock listings set, and the build refuses it unless it is marked mock."""
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INCLUDE = ("src",)                          # whole folders
INCLUDE_FILES = ("data/listings.json",)     # single files the app reads at runtime (DATA_MODE=mock)
FORBIDDEN_TOP = {"leads", "logs", "redteam", "tests", ".git", ".venv", "KILLSWITCH"}

def require_mock(path):
    """Fail the build unless the listings file declares itself mock data."""
    if json.loads(path.read_text()).get("source") != "mock":
        raise RuntimeError(f"refusing to ship {path.name}: not mock data")

def app_files(root=ROOT):
    files = []
    for top in INCLUDE:
        for p in sorted((root / top).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                files.append(p)
    for name in INCLUDE_FILES:
        p = root / name
        if not p.is_file():
            raise FileNotFoundError(f"required file missing from build: {name}")
        require_mock(p)
        files.append(p)
    return files

def forbidden(names):
    bad = []
    for name in names:
        path = Path(name)
        if path.parts[0] in FORBIDDEN_TOP or path.name.startswith(".env"):
            bad.append(name)
    return bad

def write_zip(out, root=ROOT, deps_dir=None):
    out = Path(out)
    files = app_files(root)                 # validate before creating the zip
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        if deps_dir:
            for p in sorted(Path(deps_dir).rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts:
                    z.write(p, p.relative_to(deps_dir))
        for p in files:
            z.write(p, p.relative_to(root))
    with zipfile.ZipFile(out) as z:
        bad = forbidden(z.namelist())
    if bad:
        out.unlink()
        raise RuntimeError(f"refusing to ship: {bad[:5]}")
    return out

def main():
    build = ROOT / "build"
    deps = build / "deps"
    if build.exists():
        shutil.rmtree(build)
    subprocess.run([
        sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements-lambda.txt"),
        "--target", str(deps), "--platform", "manylinux2014_aarch64",
        "--implementation", "cp", "--python-version", "3.12", "--only-binary=:all:", "--quiet",
    ], check=True)
    out = write_zip(build / "re-agent.zip", deps_dir=deps)
    print(f"{out}  {out.stat().st_size / 1e6:.1f} MB")

if __name__ == "__main__":
    main()
