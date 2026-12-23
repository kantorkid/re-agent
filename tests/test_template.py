"""The SAM template stays valid and keeps the stack's security properties as code."""
import re
import shutil
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "template.yaml"
TEXT = TEMPLATE.read_text()
T = yaml.safe_load(TEXT)          # long-form intrinsics only, so plain YAML loads it
R = T["Resources"]
SENSITIVE = ["AnthropicServiceAccountId", "AnthropicFederationRuleId", "AnthropicOrganizationId",
             "AnthropicWorkspaceId", "OriginVerifySecretArn", "AlertEmail"]


def statements(role):
    for policy in R[role]["Properties"]["Policies"]:
        yield from policy["PolicyDocument"]["Statement"]


def test_cfn_lint_passes():
    exe = shutil.which("cfn-lint")
    assert exe, "cfn-lint is a dev dependency: pip install cfn-lint"
    result = subprocess.run([exe, str(TEMPLATE)], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_no_account_ids_or_identifiers_committed():
    assert not re.search(r"(?<![0-9])[0-9]{12}(?![0-9])", TEXT.replace("[0-9]{12}", "")), "hardcoded account ID"
    assert "secret:re-agent/origin-verify-" not in TEXT, "secret ARN suffix committed"
    assert "@" not in TEXT.replace("^[^@\\\\s]+@[^@\\\\s]+$", "").replace("^[^@\\s]+@[^@\\s]+$", ""), "email committed"


def test_sensitive_parameters_have_no_defaults_and_are_hidden():
    for name in SENSITIVE:
        p = T["Parameters"][name]
        assert "Default" not in p, f"{name} must not have a default"
        assert p.get("NoEcho") is True, f"{name} must be NoEcho"


def test_only_mock_data_allowed():
    assert T["Parameters"]["DataMode"]["AllowedValues"] == ["mock"]


def test_leads_are_write_only_for_the_agent():
    leads = [s for s in statements("AgentRole") if s["Resource"] == {"Fn::GetAtt": ["LeadsTable", "Arn"]}]
    allow = [s for s in leads if s["Effect"] == "Allow"]
    deny = [s for s in leads if s["Effect"] == "Deny"]
    assert [s["Action"] for s in allow] == [["dynamodb:PutItem"]]
    assert deny and deny[0]["NotAction"] == ["dynamodb:PutItem"]


def test_wildcard_resource_only_for_web_identity_token():
    for role in ("AgentRole", "GeneratorRole", "SchedulerRole"):
        for s in statements(role):
            if s["Resource"] == "*":
                assert role == "AgentRole" and s["Action"] == "sts:GetWebIdentityToken", s


def test_secret_read_is_scoped_to_one_secret():
    reads = [s for s in statements("AgentRole") if "secretsmanager" in str(s.get("Action"))]
    assert reads == [{"Effect": "Allow", "Action": "secretsmanager:GetSecretValue",
                      "Resource": {"Ref": "OriginVerifySecretArn"}}]


def test_data_survives_stack_deletion():
    for name in ("ListingsBucket", "SessionsTable", "RateLimitsTable", "LeadsTable", "ReviewsTable"):
        assert R[name]["DeletionPolicy"] == "Retain" and R[name]["UpdateReplacePolicy"] == "Retain", name


def test_concurrency_caps_match_live():
    assert R["AgentFunction"]["Properties"]["ReservedConcurrentExecutions"] == 10
    assert R["GeneratorFunction"]["Properties"]["ReservedConcurrentExecutions"] == 1


def test_agent_env_has_no_plaintext_origin_secret():
    env = R["AgentFunction"]["Properties"]["Environment"]["Variables"]
    assert "ORIGIN_VERIFY_SECRET" not in env and "ORIGIN_VERIFY_SECRET_ARN" in env
