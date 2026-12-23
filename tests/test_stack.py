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
                        "ChatLogGroup", "GeneratorLogGroup"}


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
