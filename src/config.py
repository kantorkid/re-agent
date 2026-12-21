import os

import boto3
from anthropic import Anthropic, WorkloadIdentityCredentials
from dotenv import load_dotenv

WIF_ENVS = ("ANTHROPIC_FEDERATION_RULE_ID", "ANTHROPIC_ORGANIZATION_ID",
            "ANTHROPIC_SERVICE_ACCOUNT_ID", "ANTHROPIC_WORKSPACE_ID")
STS_REGION = "us-east-1"          # GetWebIdentityToken is regional-only
AUDIENCE = "https://api.anthropic.com"


def get_api_key():
    load_dotenv()
    key = os.getenv("ANTHROPIC_API_KEY")
    if key is None or key == "":
        raise RuntimeError("ANTHROPIC_API_KEY is not set. Add it to .env")
    return key


def sts_identity_token():
    resp = boto3.client("sts", region_name=STS_REGION).get_web_identity_token(
        Audience=[AUDIENCE], SigningAlgorithm="RS256", DurationSeconds=900)
    return resp["WebIdentityToken"]


def make_client():
    on_lambda = bool(os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))
    if on_lambda and os.environ.get("ANTHROPIC_API_KEY"):
        raise RuntimeError("static API key present on Lambda; use workload identity only")
    if os.environ.get("ANTHROPIC_FEDERATION_RULE_ID", "").strip():
        ids = {k: os.environ.get(k, "").strip() for k in WIF_ENVS}
        missing = [k for k, v in ids.items() if not v]
        if missing:
            raise RuntimeError(f"workload identity needs {', '.join(missing)}")
        return Anthropic(credentials=WorkloadIdentityCredentials(
            identity_token_provider=sts_identity_token,
            federation_rule_id=ids["ANTHROPIC_FEDERATION_RULE_ID"],
            organization_id=ids["ANTHROPIC_ORGANIZATION_ID"],
            service_account_id=ids["ANTHROPIC_SERVICE_ACCOUNT_ID"],
            workspace_id=ids["ANTHROPIC_WORKSPACE_ID"]))
    if on_lambda:
        raise RuntimeError("on Lambda without workload identity configured")
    return Anthropic(api_key=get_api_key())