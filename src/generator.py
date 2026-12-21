"""Scheduled job: evolve the mock listings and publish them to S3.

Runs as its own Lambda (EventBridge Scheduler, every 12 hours), from the same zip as the agent
with handler src.generator.handler. It reads LISTINGS_BUCKET/LISTINGS_KEY (or seeds from the
bundled mock file on the first run), evolves it with mockgen, and writes it back to that one key.
mockgen.evolve validates before returning, so nothing is written unless every check passes;
any failure raises, the run errors, and the published file is left as it was.
"""
import json
import os
import random
from collections import Counter
from datetime import datetime, timezone

import boto3
from botocore.exceptions import ClientError

from src import mockgen
from src.audit import log_event
from src.listings import DATA_PATH


def _location():
    bucket = os.environ.get("LISTINGS_BUCKET")
    if not bucket:
        raise RuntimeError("LISTINGS_BUCKET is not set: refusing to run")
    return bucket, os.environ.get("LISTINGS_KEY", "listings.json")


def _current(s3, bucket, key):
    try:
        body = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
            log_event("generator_seeded")
            return json.loads(DATA_PATH.read_text())
        raise
    return json.loads(body)


def publish(now=None, rng=None, s3=None):
    bucket, key = _location()
    s3 = s3 or boto3.client("s3")
    current = _current(s3, bucket, key)
    if not isinstance(current, dict) or current.get("source") != "mock":
        raise ValueError("refusing to evolve anything but mock data")
    new = mockgen.evolve(current, now or datetime.now(timezone.utc), rng or random.SystemRandom())
    s3.put_object(Bucket=bucket, Key=key, Body=json.dumps(new, indent=2).encode(),
                  ContentType="application/json", CacheControl="no-store")
    status = Counter(l["status"] for l in new["listings"])
    log_event("listings_published", total=len(new["listings"]),
              active=status["active"], pending=status["pending"], sold=status["sold"])
    return {"last_updated": new["last_updated"], "listings": len(new["listings"])}


def handler(event, context):
    return publish()
