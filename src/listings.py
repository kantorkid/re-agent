from pathlib import Path
from datetime import datetime, timezone, timedelta
import json
import os

DATA_PATH = Path(__file__).parent.parent / "data" / "listings.json"


def load_dataset():
    with open(DATA_PATH) as f:
        return json.load(f)

def load_listings():
    return load_dataset()["listings"]

def get_listing(listing_id):
    listings = load_listings()
    for listing in listings:
        if listing["id"] == listing_id:
             return listing
    return None

def search_listings(city, max_price=None, min_beds=None):
    matches = []
    listings = load_listings()
    for listing in listings:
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
        global _mock_stamp
        if _mock_stamp is None:
            _mock_stamp = datetime.now(timezone.utc).isoformat()
        return _mock_stamp
    return dataset["last_updated"]

def is_data_fresh(max_age_hours=24):
    now = datetime.now(timezone.utc)
    updated = datetime.fromisoformat(get_last_updated())
    return (now - updated) <= timedelta(hours=max_age_hours)

    
