"""Governance stack: drift checks that can't read data, alerts from one rule only, and a
deploy role that only main can use and that can only replace function code."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

PATH = Path(__file__).resolve().parent.parent / "infra" / "governance.yaml"
TEXT = PATH.read_text()
RES = yaml.safe_load(TEXT)["Resources"]

EXPECTED = {
    "DriftCheckRole": "AWS::IAM::Role",
    "DriftRule": "AWS::Config::ConfigRule",
    "ConfigRecorder": "AWS::Config::ConfigurationRecorder",
    "DeliveryChannel": "AWS::Config::DeliveryChannel",
    "ConfigBucket": "AWS::S3::Bucket",
    "ConfigBucketPolicy": "AWS::S3::BucketPolicy",
    "DriftAlertPublisherPolicy": "AWS::IAM::ManagedPolicy",
    "DriftAlertPublisherRole": "AWS::IAM::Role",
    "DriftAlertRule": "AWS::Events::Rule",
    "DeployRole": "AWS::IAM::Role",
}
DATA_READS = {
    "dynamodb:GetItem", "dynamodb:BatchGetItem", "dynamodb:Query", "dynamodb:Scan",
    "s3:GetObject", "s3:GetObjectVersion", "secretsmanager:GetSecretValue",
    "logs:GetLogEvents", "logs:FilterLogEvents",
}


def _props(name):
    return RES[name]["Properties"]


def _inline(role, policy):
    [p] = [p for p in _props(role)["Policies"] if p["PolicyName"] == policy]
    return {s["Sid"]: s for s in p["PolicyDocument"]["Statement"]}


def _as_list(x):
    return x if isinstance(x, list) else [x]


def test_template_lints_without_errors():
    exe = shutil.which("cfn-lint", path=str(Path(sys.executable).parent)) or shutil.which("cfn-lint")
    assert exe, "cfn-lint not installed (requirements-dev.txt)"
    r = subprocess.run([exe, str(PATH)], capture_output=True, text=True)
    assert r.returncode & 2 == 0, r.stdout + r.stderr


def test_exactly_the_expected_resources_and_all_retained():
    assert {k: v["Type"] for k, v in RES.items()} == EXPECTED
    for name, r in RES.items():
        assert r["DeletionPolicy"] == "Retain" and r["UpdateReplacePolicy"] == "Retain", name


def test_no_account_ids_or_outputs():
    assert not re.search(r"\b\d{12}\b", TEXT)
    assert "Outputs" not in yaml.safe_load(TEXT)


def test_drift_role_can_never_read_data():
    deny = _inline("DriftCheckRole", "drift-detect-no-data")["NeverReadData"]
    assert deny["Effect"] == "Deny" and deny["Resource"] == "*"
    assert set(deny["Action"]) >= DATA_READS


def test_drift_role_extra_reads_are_scoped_to_re_agent():
    extra = _inline("DriftCheckRole", "drift-detect-no-data")["ReadsSecurityAuditMisses"]
    for r in extra["Resource"]:
        arn = r if isinstance(r, str) else r["Fn::Sub"]
        assert re.split(r"[:/]", arn)[-1].startswith("re-agent"), arn
    assert not any(a.endswith(":*") or a == "*" for a in extra["Action"])


def test_drift_role_reads_config_bucket_settings_on_that_bucket_only():
    # Drift checks of the config bucket call these two reads, which SecurityAudit lacks.
    stmt = _inline("DriftCheckRole", "drift-detect-no-data")["ReadsConfigBucketSettings"]
    assert stmt["Effect"] == "Allow"
    assert sorted(stmt["Action"]) == ["s3:GetIntelligentTieringConfiguration", "s3:ListTagsForResource"]
    assert stmt["Resource"] == {"Fn::GetAtt": ["ConfigBucket", "Arn"]}


def test_drift_role_uses_only_security_audit_as_a_managed_policy():
    assert _props("DriftCheckRole")["ManagedPolicyArns"] == ["arn:aws:iam::aws:policy/SecurityAudit"]


def test_service_roles_trust_only_this_account():
    for role, service in [("DriftCheckRole", "config.amazonaws.com"), ("DriftAlertPublisherRole", "events.amazonaws.com")]:
        [stmt] = _props(role)["AssumeRolePolicyDocument"]["Statement"]
        assert stmt["Principal"] == {"Service": service}
        assert stmt["Condition"]["StringEquals"]["aws:SourceAccount"] == {"Ref": "AWS::AccountId"}, role


def test_alert_publisher_can_only_publish_to_the_alerts_topic_from_the_drift_rule():
    [stmt] = _props("DriftAlertPublisherRole")["AssumeRolePolicyDocument"]["Statement"]
    assert stmt["Condition"]["StringEquals"]["aws:SourceArn"]["Fn::Sub"].endswith(":rule/re-agent-drift-noncompliant")
    [perm] = _props("DriftAlertPublisherPolicy")["PolicyDocument"]["Statement"]
    assert perm["Action"] == ["sns:Publish"]
    assert [r["Fn::Sub"] for r in perm["Resource"]] == ["arn:aws:sns:us-east-1:${AWS::AccountId}:re-agent-alerts"]


def test_alert_rule_fires_only_on_non_compliant_drift_results():
    p = _props("DriftAlertRule")
    assert p["EventBusName"] == "default" and p["State"] == "ENABLED"
    assert p["EventPattern"] == {
        "source": ["aws.config"],
        "detail-type": ["Config Rules Compliance Change"],
        "detail": {
            "configRuleName": ["cloudformation-stack-drift-detection-check"],
            "newEvaluationResult": {"complianceType": ["NON_COMPLIANT"]},
        },
    }
    [t] = p["Targets"]
    assert t["RoleArn"] == {"Fn::GetAtt": ["DriftAlertPublisherRole", "Arn"]}


def test_drift_rule_runs_as_the_drift_role_daily():
    p = _props("DriftRule")
    assert p["Source"] == {"Owner": "AWS", "SourceIdentifier": "CLOUDFORMATION_STACK_DRIFT_DETECTION_CHECK"}
    assert p["InputParameters"]["cloudformationRoleArn"] == {"Fn::GetAtt": ["DriftCheckRole", "Arn"]}
    assert p["MaximumExecutionFrequency"] == "TwentyFour_Hours"


def test_recorder_records_only_cloudformation_stacks():
    g = _props("ConfigRecorder")["RecordingGroup"]
    assert g["AllSupported"] is False and g["ResourceTypes"] == ["AWS::CloudFormation::Stack"]


def test_config_bucket_is_private_and_blocks_sse_c():
    b = _props("ConfigBucket")
    assert all(b["PublicAccessBlockConfiguration"].values())
    assert b["OwnershipControls"]["Rules"] == [{"ObjectOwnership": "BucketOwnerEnforced"}]
    rule = b["BucketEncryption"]["ServerSideEncryptionConfiguration"][0]
    assert rule["BlockedEncryptionTypes"]["EncryptionType"] == ["SSE-C"]


def test_only_config_in_this_account_can_write_to_the_config_bucket():
    for s in _props("ConfigBucketPolicy")["PolicyDocument"]["Statement"]:
        if s["Effect"] == "Allow":
            assert s["Principal"] == {"Service": "config.amazonaws.com"}, s["Sid"]
            assert s["Condition"]["StringEquals"]["AWS:SourceAccount"] == {"Ref": "AWS::AccountId"}, s["Sid"]


def test_deploy_role_trusts_only_this_repos_main_branch_exactly():
    [stmt] = _props("DeployRole")["AssumeRolePolicyDocument"]["Statement"]
    assert stmt["Action"] == "sts:AssumeRoleWithWebIdentity"
    assert set(stmt["Condition"]) == {"StringEquals"}, "no StringLike wildcards"
    cond = stmt["Condition"]["StringEquals"]
    assert cond["token.actions.githubusercontent.com:aud"] == "sts.amazonaws.com"
    assert cond["token.actions.githubusercontent.com:sub"] == "repo:kantorkid@104721203/re-agent@1478848533:ref:refs/heads/main"


def test_deploy_role_can_only_upload_builds_and_replace_function_code():
    stmts = _inline("DeployRole", "deploy-code-only")
    assert set(stmts) == {"UploadAndReadBuilds", "DeployCodeOnly"}
    assert stmts["UploadAndReadBuilds"]["Action"] == ["s3:PutObject", "s3:GetObject"]
    assert stmts["UploadAndReadBuilds"]["Resource"]["Fn::Sub"].endswith("/lambda/*")
    assert set(stmts["DeployCodeOnly"]["Action"]) == {
        "lambda:UpdateFunctionCode", "lambda:GetFunction", "lambda:GetFunctionConfiguration"}
    funcs = [r["Fn::Sub"].rsplit(":", 1)[1] for r in _as_list(stmts["DeployCodeOnly"]["Resource"])]
    assert funcs == ["re-agent", "re-agent-listings-generator"]
    assert "ManagedPolicyArns" not in _props("DeployRole")
