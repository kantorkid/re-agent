"""GitHub Actions workflows: pinned actions, least privilege, and deploys from main only."""
import re
from pathlib import Path

import yaml

WF_DIR = Path(__file__).resolve().parent.parent / ".github" / "workflows"
WORKFLOWS = {p.name: (p.read_text(), yaml.safe_load(p.read_text())) for p in sorted(WF_DIR.glob("*.yml"))}
DEPLOY_TEXT, DEPLOY = WORKFLOWS["deploy.yml"]


def _on(wf):
    return wf.get("on", wf.get(True))     # PyYAML reads a bare `on:` key as True


def _uses(wf):
    for job in wf["jobs"].values():
        for step in job.get("steps", []):
            if "uses" in step:
                yield step["uses"]


def test_every_action_is_pinned_to_a_commit_sha():
    for name, (_, wf) in WORKFLOWS.items():
        for ref in _uses(wf):
            assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", ref), f"{name}: {ref} is not pinned to a full SHA"


def test_no_pull_request_target_anywhere():
    for name, (text, _) in WORKFLOWS.items():
        assert "pull_request_target" not in text, name


def test_no_account_ids_or_role_arns_in_workflows():
    for name, (text, _) in WORKFLOWS.items():
        assert not re.search(r"\b\d{12}\b", text), f"{name}: 12-digit account ID"
        assert "arn:aws:iam::" not in text, f"{name}: hard-coded role ARN"


def test_workflows_default_to_read_only():
    for name, (_, wf) in WORKFLOWS.items():
        assert wf.get("permissions") == {"contents": "read"}, name


def test_deploy_runs_only_from_main():
    on = _on(DEPLOY)
    assert set(on) == {"push", "workflow_dispatch"}, "deploy must not run on pull requests"
    assert on["push"] == {"branches": ["main"]}
    assert DEPLOY["jobs"]["deploy"]["if"] == "github.ref == 'refs/heads/main'"


def test_only_the_deploy_job_can_request_an_oidc_token():
    for name, (_, wf) in WORKFLOWS.items():
        for job_name, job in wf["jobs"].items():
            perms = job.get("permissions", {})
            if (name, job_name) == ("deploy.yml", "deploy"):
                assert perms == {"contents": "read", "id-token": "write"}
            else:
                assert "id-token" not in perms, f"{name}:{job_name}"


def test_deploy_waits_for_the_full_test_suite():
    assert DEPLOY["jobs"]["deploy"]["needs"] == "test"
    test_steps = [s.get("run", "") for s in DEPLOY["jobs"]["test"]["steps"]]
    assert "python -m pytest -q" in test_steps


def test_deploy_uses_the_guarded_build_and_verifies_what_it_shipped():
    assert "python scripts/build_lambda.py" in DEPLOY_TEXT
    assert "secrets.AWS_DEPLOY_ROLE_ARN" in DEPLOY_TEXT
    assert "CodeSha256" in DEPLOY_TEXT and "wait function-updated-v2" in DEPLOY_TEXT
    assert "lambda/re-agent/${GITHUB_SHA}.zip" in DEPLOY_TEXT


def test_deploys_never_overlap_or_cancel_midway():
    assert DEPLOY["concurrency"] == {"group": "deploy-production", "cancel-in-progress": False}


def test_checkouts_do_not_keep_the_github_token():
    for name, (_, wf) in WORKFLOWS.items():
        for job in wf["jobs"].values():
            for step in job.get("steps", []):
                if step.get("uses", "").startswith("actions/checkout@"):
                    assert step.get("with", {}).get("persist-credentials") is False, name
