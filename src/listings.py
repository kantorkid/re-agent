from pathlib import Path
from datetime import datetime, timezone, timedelta
import json
import os
import time

import boto3

from src.audit import log_event

DATA_PATH = Path(__file__).parent.parent / "data" / "listings.json"
CACHE_TTL_SECONDS = 300          # the generator publishes every 12 h; 5 min staleness is plenty
_clock = time.monotonic          # patched in tests
_cache = {"at": None, "data": None}


def _load_bundled():
    with open(DATA_PATH) as f:
        return json.load(f)


def _s3_location():
    """S3 is used only when LISTINGS_BUCKET is set (Lambda). Local dev and tests read the bundled file."""
    bucket = os.environ.get("LISTINGS_BUCKET")
    return (bucket, os.environ.get("LISTINGS_KEY", "listings.json")) if bucket else None


def load_dataset():
    location = _s3_location()
    if location is None:
        return _load_bundled()
    now = _clock()
    if _cache["data"] is not None and now - _cache["at"] < CACHE_TTL_SECONDS:
        return _cache["data"]
    try:
        body = boto3.client("s3").get_object(Bucket=location[0], Key=location[1])["Body"].read()
        data = json.loads(body)
    except Exception as error:
        # Never crash a search because S3 hiccupped: serve the bundled mock set and say so in the audit log.
        log_event("listings_fallback", error=type(error).__name__)
        data = _load_bundled()
    _cache.update(at=now, data=data)
    return data


def load_listings():
    return load_dataset()["listings"]


def get_listing(listing_id):
    for listing in load_listings():
        if listing["id"] == listing_id:
            return listing
    return None


def search_listings(city, max_price=None, min_beds=None):
    matches = []
    for listing in load_listings():
        if listing["city"] == city and listing["status"] == "active" and (max_price is None or listing["price"] <= max_price) and (min_beds is None or listing["beds"] >= min_beds):
            matches.append(listing)
    return matches


_mock_stamp = None


def data_mode():
    return os.environ.get("DATA_MODE", "live")


def get_last_updated():
    dataset = load_dataset()
    if data_mode() == "mock":
        if dataset.get("source") != "mock":
            raise RuntimeError("DATA_MODE=mock refused: data source is not mock")
        if dataset.get("generator") == "mockgen":
            return dataset["last_updated"]       # real time the generator published this file
        global _mock_stamp
        if _mock_stamp is None:
            _mock_stamp = datetime.now(timezone.utc).isoformat()
        return _mock_stamp
    return dataset["last_updated"]


def is_data_fresh(max_age_hours=24):
    now = datetime.now(timezone.utc)
    updated = datetime.fromisoformat(get_last_updated())
    return (now - updated) <= timedelta(hours=max_age_hours)
