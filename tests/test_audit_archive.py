"""Audit archive stack: only audit records leave CloudWatch, and they land in a locked, private bucket."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import yaml


PATH = Path(__file__).resolve().parent.parent / "infra" / "audit-archive.yaml"
TEXT = PATH.read_text()
TPL = yaml.safe_load(TEXT)
RES = TPL["Resources"]
BUCKET = RES["AuditArchiveBucket"]["Properties"]


def _of_type(t):
    return {k: v for k, v in RES.items() if v["Type"] == t}


def test_template_lints_without_errors():
    exe = shutil.which("cfn-lint", path=str(Path(sys.executable).parent)) or shutil.which("cfn-lint")
    assert exe, "cfn-lint not installed (requirements-dev.txt)"
    r = subprocess.run([exe, str(PATH)], capture_output=True, text=True)
    assert r.returncode & 2 == 0, r.stdout + r.stderr


def test_bucket_is_retained_even_if_the_stack_is_deleted():
    b = RES["AuditArchiveBucket"]
    assert b["DeletionPolicy"] == "Retain" and b["UpdateReplacePolicy"] == "Retain"


def test_object_lock_governance_seven_years():
    assert BUCKET["ObjectLockEnabled"] is True
    lock = BUCKET["ObjectLockConfiguration"]
    assert lock["ObjectLockEnabled"] == "Enabled"
    assert lock["Rule"]["DefaultRetention"] == {"Mode": "GOVERNANCE", "Years": 7}
    assert BUCKET["VersioningConfiguration"]["Status"] == "Enabled"


def test_bucket_is_private_encrypted_and_tls_only():
    assert all(BUCKET["PublicAccessBlockConfiguration"].values())
    rule = BUCKET["BucketEncryption"]["ServerSideEncryptionConfiguration"][0]
    assert rule["BlockedEncryptionTypes"]["EncryptionType"] == ["SSE-C"]
    stmt = RES["AuditArchiveBucketPolicy"]["Properties"]["PolicyDocument"]["Statement"][0]
    assert stmt["Effect"] == "Deny" and stmt["Condition"]["Bool"]["aws:SecureTransport"] == "false"


def test_lifecycle_moves_small_files_to_deep_archive_and_keeps_seven_years():
    lc = BUCKET["LifecycleConfiguration"]
    # Audit batches are small; the 128K default would stop them ever transitioning.
    assert lc["TransitionDefaultMinimumObjectSize"] == "varies_by_storage_class"
    rule = lc["Rules"][0]
    assert rule["Transitions"] == [{"StorageClass": "DEEP_ARCHIVE", "TransitionInDays": 90}]
    assert rule["ExpirationInDays"] >= 7 * 365 + 2


def test_only_audit_records_are_copied_from_the_chat_log_group():
    f = RES["AuditSubscriptionFilter"]["Properties"]
    assert f["LogGroupName"] == "/aws/lambda/re-agent"
    assert f["FilterPattern"] == "{ $.prev_hash = * }"


def test_roles_are_scoped_to_this_account_and_never_wildcard():
    for name, role in _of_type("AWS::IAM::Role").items():
        trust = role["Properties"]["AssumeRolePolicyDocument"]["Statement"][0]
        assert "Condition" in trust, f"{name} trust policy has no source condition"
        for pol in role["Properties"]["Policies"]:
            for st in pol["PolicyDocument"]["Statement"]:
                actions = st["Action"] if isinstance(st["Action"], list) else [st["Action"]]
                assert not any(a == "*" or a.endswith(":*") for a in actions), name
                assert st["Resource"] != "*", name


def test_firehose_cannot_delete_or_change_lock_settings():
    role = RES["FirehoseRole"]["Properties"]
    actions = {a for p in role["Policies"] for s in p["PolicyDocument"]["Statement"]
               for a in (s["Action"] if isinstance(s["Action"], list) else [s["Action"]])}
    assert not {a for a in actions if "Delete" in a or "Retention" in a or "Bypass" in a}


def test_log_groups_expire_after_30_days():
    for name, res in _of_type("AWS::Logs::LogGroup").items():
        assert res["Properties"].get("RetentionInDays") == 30, name


def test_no_account_id_in_template():
    assert not re.search(r"\b\d{12}\b", TEXT)
