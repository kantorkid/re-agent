"""The CloudFront origin-verify secret.

Production reads it from Secrets Manager by ARN (ORIGIN_VERIFY_SECRET_ARN) and caches it per container.
Local runs and the old setup read the plain env var (ORIGIN_VERIFY_SECRET); empty means local mode.

Fail closed: if the ARN is set but the secret can't be read, return a value no request can match
(HTTP headers cannot contain NUL), so the middleware rejects everything instead of switching to local mode.
The secret value is never logged.
"""
import logging
import os
import secrets
import time

import boto3

PLAIN_ENV = "ORIGIN_VERIFY_SECRET"
ARN_ENV = "ORIGIN_VERIFY_SECRET_ARN"
RETRY_AFTER = 60   # seconds before retrying a failed read
UNAVAILABLE = "\x00unavailable-" + secrets.token_hex(32)

log = logging.getLogger(__name__)
_cache = {"arn": None, "value": None, "failed_at": None}


def _fetch(arn):
    resp = boto3.client("secretsmanager").get_secret_value(SecretId=arn)
    return (resp.get("SecretString") or "").strip()


def reset_cache():
    _cache.update(arn=None, value=None, failed_at=None)


def origin_secret(now=time.monotonic):
    arn = os.environ.get(ARN_ENV, "").strip()
    if not arn:
        return os.environ.get(PLAIN_ENV, "")
    if _cache["arn"] == arn:
        if _cache["value"]:
            return _cache["value"]
        if _cache["failed_at"] is not None and now() - _cache["failed_at"] < RETRY_AFTER:
            return UNAVAILABLE
    try:
        value = _fetch(arn)
    except Exception as exc:   # any failure: deny, never fall back to local mode
        log.error("origin secret unavailable (%s); rejecting requests", type(exc).__name__)
        value = ""
    _cache["arn"] = arn
    if value:
        _cache.update(value=value, failed_at=None)
        return value
    _cache.update(value=None, failed_at=now())
    return UNAVAILABLE
