"""The re-agent stack template: imported resources must be adopted, never recreated or deleted."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

PATH = Path(__file__).resolve().parent.parent / "infra" / "stack.yaml"
TEXT = PATH.read_text()
TPL = yaml.safe_load(TEXT)
RES = TPL["Resources"]


def test_template_lints_without_errors():
    exe = shutil.which("cfn-lint", path=str(Path(sys.executable).parent)) or shutil.which("cfn-lint")
    assert exe, "cfn-lint not installed (requirements-dev.txt)"
    r = subprocess.run([exe, str(PATH)], capture_output=True, text=True)
    assert r.returncode & 2 == 0, r.stdout + r.stderr  # bit 2 = errors; warnings allowed


def test_every_resource_is_retained_on_delete_and_replace():
    for name, res in RES.items():
        assert res.get("DeletionPolicy") == "Retain", name
        assert res.get("UpdateReplacePolicy") == "Retain", name


def test_exactly_the_imported_resources():
    assert set(RES) == {"SessionsTable", "RateLimitsTable", "LeadsTable", "ReviewsTable",
                        "ListingsBucket", "ListingsBucketPolicy",
                        "ChatLogGroup", "GeneratorLogGroup",
                        "ChatRole", "GeneratorRole", "SchedulerRole", "AlertsTopic",
                        "GeneratorErrorsAlarm", "ListingsStaleAlarm", "ToolErrorsAlarm",
                        "ListingsSchedule", "ArtifactsBucket", "ArtifactsBucketPolicy"}


def test_no_account_id_or_outputs():
    assert not re.search(r"\b\d{12}\b", TEXT)
    assert "Outputs" not in TPL


def test_leads_keep_their_protections():
    p = RES["LeadsTable"]["Properties"]
    assert p["DeletionProtectionEnabled"] is True
    assert p["PointInTimeRecoverySpecification"]["PointInTimeRecoveryEnabled"] is True


def test_bucket_stays_private_and_tls_only():
    b = RES["ListingsBucket"]["Properties"]
    assert all(b["PublicAccessBlockConfiguration"].values())
    stmt = RES["ListingsBucketPolicy"]["Properties"]["PolicyDocument"]["Statement"][0]
    assert stmt["Effect"] == "Deny" and stmt["Condition"]["Bool"]["aws:SecureTransport"] == "false"


def test_bucket_matches_live_extras_so_updates_cannot_drop_them():
    b = RES["ListingsBucket"]["Properties"]
    rule = b["BucketEncryption"]["ServerSideEncryptionConfiguration"][0]
    assert rule["BlockedEncryptionTypes"]["EncryptionType"] == ["SSE-C"]
    assert b["LifecycleConfiguration"]["TransitionDefaultMinimumObjectSize"] == "all_storage_classes_128K"


def test_log_groups_are_the_two_lambda_groups():
    assert RES["ChatLogGroup"]["Properties"]["LogGroupName"] == "/aws/lambda/re-agent"
    gen = RES["GeneratorLogGroup"]["Properties"]
    assert gen["LogGroupName"] == "/aws/lambda/re-agent-listings-generator"
    assert gen["RetentionInDays"] == 30


def test_every_log_group_expires_after_30_days():
    """Operational logs are deleted after 30 days (data minimisation); no group keeps logs forever."""
    for name, res in RES.items():
        if res["Type"] == "AWS::Logs::LogGroup":
            assert res["Properties"].get("RetentionInDays") == 30, name


def _statements(role):
    for pol in RES[role]["Properties"]["Policies"]:
        for st in pol["PolicyDocument"]["Statement"]:
            yield pol["PolicyName"], st


def test_secret_arn_and_email_never_in_repo():
    """The secret ARN (with its random suffix) and the alert email stay out of this public file."""
    assert not re.search(r"secret:re-agent/origin-verify-[A-Za-z0-9]{6}\b", TEXT)
    assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", TEXT)
    secret = [st for name, st in _statements("ChatRole") if name == "read-origin-verify-secret"]
    assert secret[0]["Resource"] == {"Ref": "OriginVerifySecretArn"}


def test_chat_role_writes_leads_but_can_never_read_them():
    sts = {st.get("Sid"): st for _, st in _statements("ChatRole")}
    assert sts["LeadsWriteOnly"]["Action"] == ["dynamodb:PutItem"]
    deny = sts["LeadsNeverReadOrDelete"]
    assert deny["Effect"] == "Deny" and deny["NotAction"] == ["dynamodb:PutItem"]
    assert deny["Resource"] == {"Fn::GetAtt": ["LeadsTable", "Arn"]}


def test_only_wildcard_resource_is_the_wif_token():
    """AWS requires Resource "*" for sts:GetWebIdentityToken; nothing else may use it."""
    for role in ("ChatRole", "GeneratorRole", "SchedulerRole"):
        for _, st in _statements(role):
            if st.get("Resource") == "*":
                assert role == "ChatRole" and st["Action"] == "sts:GetWebIdentityToken"


def test_scheduler_can_only_invoke_the_generator():
    sts = list(_statements("SchedulerRole"))
    assert len(sts) == 1 and sts[0][1]["Action"] == "lambda:InvokeFunction"
    assert sts[0][1]["Resource"]["Fn::Sub"].endswith(":function:re-agent-listings-generator")
    target = RES["ListingsSchedule"]["Properties"]["Target"]
    assert target["RoleArn"] == {"Fn::GetAtt": ["SchedulerRole", "Arn"]}
    assert target["Arn"]["Fn::Sub"].endswith(":function:re-agent-listings-generator")


def test_every_alarm_notifies_the_alerts_topic():
    alarms = [r for r in RES.values() if r["Type"] == "AWS::CloudWatch::Alarm"]
    assert len(alarms) == 3
    for a in alarms:
        assert a["Properties"]["AlarmActions"] == [{"Ref": "AlertsTopic"}]
        assert a["Properties"]["ActionsEnabled"] is True


def test_every_role_trusts_only_this_account():
    """Confused-deputy protection: each role can be assumed only on behalf of this account."""
    for name in ("ChatRole", "GeneratorRole", "SchedulerRole"):
        for st in RES[name]["Properties"]["AssumeRolePolicyDocument"]["Statement"]:
            cond = st.get("Condition", {}).get("StringEquals", {})
            assert cond.get("aws:SourceAccount") == {"Ref": "AWS::AccountId"}, name


def test_artifacts_bucket_is_private_versioned_and_tls_only():
    """Holds Lambda code packages: private, versioned (so a release can be traced and rolled back), TLS-only."""
    b = RES["ArtifactsBucket"]["Properties"]
    assert b["BucketName"] == {"Fn::Sub": "re-agent-artifacts-${AWS::AccountId}"}
    assert all(b["PublicAccessBlockConfiguration"].values())
    assert b["VersioningConfiguration"]["Status"] == "Enabled"
    assert b["OwnershipControls"]["Rules"][0]["ObjectOwnership"] == "BucketOwnerEnforced"
    rule = b["BucketEncryption"]["ServerSideEncryptionConfiguration"][0]
    assert rule["BlockedEncryptionTypes"]["EncryptionType"] == ["SSE-C"]
    stmt = RES["ArtifactsBucketPolicy"]["Properties"]["PolicyDocument"]["Statement"][0]
    assert stmt["Effect"] == "Deny" and stmt["Condition"]["Bool"]["aws:SecureTransport"] == "false"
