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
                        "ListingsSchedule", "ArtifactsBucket", "ArtifactsBucketPolicy",
                        "ChatFunction", "ChatFunctionUrl", "ChatUrlPublicAccessPermission",
                        "ChatUrlInvokePermission", "GeneratorFunction"}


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


WIF_PARAMS = ("AnthropicFederationRuleId", "AnthropicOrganizationId",
              "AnthropicServiceAccountId", "AnthropicWorkspaceId")


def _env(fn):
    return RES[fn]["Properties"]["Environment"]["Variables"]


def test_lambdas_only_ever_run_on_mock_data():
    for fn in ("ChatFunction", "GeneratorFunction"):
        assert _env(fn)["DATA_MODE"] == "mock", fn


def test_identity_ids_are_noecho_parameters_never_literals():
    """The workload identity IDs and the secret ARN reach Lambda only through NoEcho parameters."""
    params = TPL["Parameters"]
    for name in WIF_PARAMS + ("OriginVerifySecretArn",):
        assert params[name]["NoEcho"] is True and "Default" not in params[name], name
    env = _env("ChatFunction")
    for var, param in zip(("ANTHROPIC_FEDERATION_RULE_ID", "ANTHROPIC_ORGANIZATION_ID",
                           "ANTHROPIC_SERVICE_ACCOUNT_ID", "ANTHROPIC_WORKSPACE_ID"), WIF_PARAMS):
        assert env[var] == {"Ref": param}, var
    assert env["ORIGIN_VERIFY_SECRET_ARN"] == {"Ref": "OriginVerifySecretArn"}


def test_lambda_code_comes_only_from_the_artifacts_bucket():
    for fn in ("ChatFunction", "GeneratorFunction"):
        code = RES[fn]["Properties"]["Code"]
        assert code["S3Bucket"] == {"Ref": "ArtifactsBucket"}, fn
        assert code["S3Key"].startswith("lambda/"), fn
        assert "ZipFile" not in code, fn


def test_reserved_concurrency_caps_cost_and_load():
    assert RES["ChatFunction"]["Properties"]["ReservedConcurrentExecutions"] == 10
    assert RES["GeneratorFunction"]["Properties"]["ReservedConcurrentExecutions"] == 1


def test_lambdas_log_to_their_30_day_groups():
    assert RES["ChatFunction"]["Properties"]["LoggingConfig"]["LogGroup"] == {"Ref": "ChatLogGroup"}
    assert RES["GeneratorFunction"]["Properties"]["LoggingConfig"]["LogGroup"] == {"Ref": "GeneratorLogGroup"}


def test_public_invoke_is_only_possible_through_the_function_url():
    """Anyone may call the URL, but nobody outside the account may invoke the function directly."""
    assert RES["ChatFunctionUrl"]["Properties"]["AuthType"] == "NONE"
    perms = {k: r["Properties"] for k, r in RES.items() if r["Type"] == "AWS::Lambda::Permission"}
    assert set(perms) == {"ChatUrlPublicAccessPermission", "ChatUrlInvokePermission"}
    pub = perms["ChatUrlPublicAccessPermission"]
    assert pub["Action"] == "lambda:InvokeFunctionUrl" and pub["FunctionUrlAuthType"] == "NONE"
    inv = perms["ChatUrlInvokePermission"]
    assert inv["Action"] == "lambda:InvokeFunction" and inv["InvokedViaFunctionUrl"] is True


def test_no_role_can_create_log_groups():
    """The stack owns every log group (30-day retention); a function creating its own would skip that."""
    for role in ("ChatRole", "GeneratorRole", "SchedulerRole"):
        for _, st in _statements(role):
            if st["Effect"] != "Allow":
                continue
            actions = st["Action"] if isinstance(st["Action"], list) else [st["Action"]]
            assert "logs:CreateLogGroup" not in actions, role


def test_only_the_chat_role_reads_secrets_and_only_one():
    """Ported from the SAM template tests: exactly one secrets statement in the whole stack."""
    found = [(role, st) for role in ("ChatRole", "GeneratorRole", "SchedulerRole")
             for _, st in _statements(role) if "secretsmanager" in str(st.get("Action"))]
    assert found == [("ChatRole", {"Effect": "Allow", "Action": "secretsmanager:GetSecretValue",
                                   "Resource": {"Ref": "OriginVerifySecretArn"}})]


def test_no_function_holds_the_origin_secret_in_plaintext():
    """Ported from the SAM template tests: Lambda gets the secret's ARN, never its value."""
    for fn in ("ChatFunction", "GeneratorFunction"):
        assert "ORIGIN_VERIFY_SECRET" not in _env(fn), fn
