"""Listings from S3 (published by the generator), with cache, fallback, and the real update time."""
import json
from datetime import datetime, timedelta, timezone

import boto3
import pytest

from src import audit, listings

BUCKET = "re-agent-test-listings"


def generated(last_updated, source="mock"):
    return {"source": source, "generator": "mockgen", "last_updated": last_updated,
            "listings": [{"id": "VB-9001", "address": "10 Demo Ln", "city": "Virginia Beach", "zip": "23456",
                          "price": 400000, "beds": 3, "baths": 2, "sqft": 1700, "property_type": "single_family",
                          "status": "active", "year_built": 2000, "description": "Ranch-style home.", "photo": "p01.jpg"}]}


@pytest.fixture
def s3(fake_aws, monkeypatch):
    monkeypatch.setattr(listings, "_cache", {"at": None, "data": None})
    monkeypatch.setattr(listings, "_mock_stamp", None)
    monkeypatch.setenv("LISTINGS_BUCKET", BUCKET)
    monkeypatch.setenv("LISTINGS_KEY", "listings.json")
    monkeypatch.setenv("DATA_MODE", "mock")
    client = boto3.client("s3")
    client.create_bucket(Bucket=BUCKET)
    return client


def put(client, dataset):
    client.put_object(Bucket=BUCKET, Key="listings.json", Body=json.dumps(dataset).encode())


def events():
    path = audit.AUDIT_FILE
    return [json.loads(l)["event"] for l in path.read_text().splitlines()] if path.exists() else []


def test_reads_the_generated_file_from_s3(s3):
    put(s3, generated(datetime.now(timezone.utc).isoformat()))
    assert [l["id"] for l in listings.load_listings()] == ["VB-9001"]


def test_cached_for_five_minutes_then_reloaded(s3, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(listings, "_clock", lambda: clock[0])
    put(s3, generated(datetime.now(timezone.utc).isoformat()))
    listings.load_dataset()
    s3.delete_object(Bucket=BUCKET, Key="listings.json")
    clock[0] += 299
    assert listings.load_listings()[0]["id"] == "VB-9001"          # still cached: S3 not called
    new = generated(datetime.now(timezone.utc).isoformat())
    new["listings"][0]["id"] = "VB-9002"
    put(s3, new)
    clock[0] += 2
    assert listings.load_listings()[0]["id"] == "VB-9002"          # TTL passed: reloaded


def test_s3_failure_falls_back_to_bundled_and_is_logged(s3):
    # bucket exists, object missing
    ids = [l["id"] for l in listings.load_listings()]
    assert ids and "VB-9001" not in ids                               # bundled mock set served
    assert "listings_fallback" in events()


def test_real_update_time_is_reported_for_generated_data(s3):
    stamp = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat()
    put(s3, generated(stamp))
    assert listings.get_last_updated() == stamp
    assert listings.is_data_fresh() is True


def test_generated_data_older_than_a_day_is_stale(s3):
    # If the 12-hour schedule stops, the agent must say listings are unavailable, not serve old data as current.
    put(s3, generated((datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()))
    assert listings.is_data_fresh() is False


def test_non_mock_file_in_s3_is_refused_in_mock_mode(s3):
    put(s3, generated(datetime.now(timezone.utc).isoformat(), source="rein"))
    with pytest.raises(RuntimeError, match="not mock"):
        listings.get_last_updated()


def test_without_bucket_env_the_bundled_file_is_used(monkeypatch):
    monkeypatch.delenv("LISTINGS_BUCKET", raising=False)
    monkeypatch.setattr(listings, "_cache", {"at": None, "data": None})
    assert listings.load_dataset() == json.loads(listings.DATA_PATH.read_text())
