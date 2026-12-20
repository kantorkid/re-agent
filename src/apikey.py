"""Load the Anthropic key from Secrets Manager on Lambda; .env stays the local path."""
import os
import boto3
from botocore.exceptions import ClientError

SECRET_ID_ENV = "ANTHROPIC_SECRET_ID"

def load_anthropic_key():
    """Return True if loaded from Secrets Manager, False in local mode. Raise on any failure."""
    secret_id = os.environ.get(SECRET_ID_ENV, "").strip()
    if not secret_id:
        return False
    try:
        value = boto3.client("secretsmanager").get_secret_value(SecretId=secret_id)["SecretString"]
    except ClientError as e:
        # Error code only: never include the secret or the full response.
        raise RuntimeError(f"could not load API key ({e.response['Error']['Code']})") from None
    if not value.strip():
        raise RuntimeError("API key secret is empty")
    os.environ["ANTHROPIC_API_KEY"] = value.strip()
    return True