"""Scheduled generator: evolve the mock listings and publish them to one S3 key."""
import json
import random
from datetime import datetime, timedelta, timezone

import boto3
import pytest

from src import audit, generator, listings

BUCKET, KEY = "re-agent-listings-test", "listings.json"
T0 = datetime(2026, 12, 22, 0, 0, tzinfo=timezone.utc)


@pytest.fixture
def s3(fake_aws, monkeypatch):
    monkeypatch.setenv("LISTINGS_BUCKET", BUCKET)
    monkeypatch.setenv("LISTINGS_KEY", KEY)
    client = boto3.client("s3", region_name="us-east-1")
    client.create_bucket(Bucket=BUCKET)
    return client


def stored(s3):
    return json.loads(s3.get_object(Bucket=BUCKET, Key=KEY)["Body"].read())


def events():
    path = audit.AUDIT_FILE
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def test_first_run_seeds_from_bundled_mock_and_publishes(s3):
    out = generator.publish(now=T0, rng=random.Random(1))
    data = stored(s3)
    assert data["source"] == "mock" and data["generator"] == "mockgen"
    assert data["last_updated"] == T0.isoformat() == out["last_updated"]
    assert out["listings"] == len(data["listings"]) > 0
    assert "generator_seeded" in [e["event"] for e in events()]


def test_next_run_evolves_what_is_already_published(s3):
    generator.publish(now=T0, rng=random.Random(1))
    first = stored(s3)
    generator.publish(now=T0 + timedelta(days=4), rng=random.Random(2))
    second = stored(s3)
    assert second["last_updated"] == (T0 + timedelta(days=4)).isoformat()
    assert set(first.get("retired_ids", [])) <= set(second.get("retired_ids", []))


def test_writes_only_the_one_configured_key(s3):
    generator.publish(now=T0, rng=random.Random(1))
    keys = [o["Key"] for o in s3.list_objects_v2(Bucket=BUCKET).get("Contents", [])]
    assert keys == [KEY]
    head = s3.head_object(Bucket=BUCKET, Key=KEY)
    assert head["ContentType"] == "application/json"


def test_refuses_without_a_bucket(fake_aws, monkeypatch):
    monkeypatch.delenv("LISTINGS_BUCKET", raising=False)
    with pytest.raises(RuntimeError, match="LISTINGS_BUCKET"):
        generator.publish(now=T0, rng=random.Random(1))


def test_never_evolves_non_mock_data(s3):
    s3.put_object(Bucket=BUCKET, Key=KEY, Body=json.dumps({"source": "mls", "listings": []}))
    with pytest.raises(ValueError, match="mock"):
        generator.publish(now=T0, rng=random.Random(1))
    assert stored(s3)["source"] == "mls"          # untouched


@pytest.mark.parametrize("body", [b"not json", json.dumps({"source": "mock", "listings": [{"id": "X"}]}).encode()])
def test_bad_published_file_fails_loudly_and_is_left_alone(s3, body):
    s3.put_object(Bucket=BUCKET, Key=KEY, Body=body)
    with pytest.raises(Exception):
        generator.publish(now=T0, rng=random.Random(1))
    assert s3.get_object(Bucket=BUCKET, Key=KEY)["Body"].read() == body


def test_publish_log_has_counts_but_no_listing_content(s3):
    generator.publish(now=T0, rng=random.Random(1))
    (event,) = [e for e in events() if e["event"] == "listings_published"]
    assert set(event["details"]) == {"total", "active", "pending", "sold"}
    text = audit.AUDIT_FILE.read_text()
    assert "Example" not in text and "$" not in text and "description" not in text


def test_handler_publishes(s3):
    result = generator.handler({}, None)
    assert result["listings"] == len(stored(s3)["listings"])


def test_agent_reads_what_the_generator_published(s3, monkeypatch):
    # End to end: generator writes, the agent's loader reads it and reports the real publish time.
    monkeypatch.setenv("DATA_MODE", "mock")
    monkeypatch.setattr(listings, "_cache", {"at": None, "data": None})
    generator.publish(now=T0, rng=random.Random(1))
    assert listings.get_last_updated() == T0.isoformat()
    assert {l["id"] for l in listings.load_listings()} == {l["id"] for l in stored(s3)["listings"]}
