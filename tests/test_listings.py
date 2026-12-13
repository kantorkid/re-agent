from src.listings import load_listings, get_listing, search_listings, get_last_updated, is_data_fresh
from datetime import datetime, timezone, timedelta
from src import listings
import pytest
import json
from pathlib import Path

def test_load_listings_returns_all_14():
    assert len(load_listings()) == 14

def test_get_listing_finds_vb1001():
    assert get_listing("VB-1001")["address"] == "2412 Example Ln"

def test_get_listing_return_pt4003():
    assert get_listing("PT-4003")["address"] == "4412 Demo Blvd"
    
def test_get_listing_return_None():
    assert get_listing("asdkflj") is None

def test_search_listing_Norfolk_returns_3_listings():
    assert len(search_listings("Norfolk")) == 3

def test_search_listing_VB_returns_MaxPrice():
    assert len(search_listings("Virginia Beach", 400000)) == 2

def test_search_listing_VB_returns_MinBeds():
    assert len(search_listings("Virginia Beach", None, 3)) == 3

def test_search_listing_Atlanta_returns_empty_list():
    assert search_listings("Atlanta") == []

def test_get_last_updated(monkeypatch):
    fake = {"last_updated": "2020-01-01T00:00:00Z", "listings": []}
    monkeypatch.setattr(listings, "load_dataset", lambda: fake)
    assert listings.get_last_updated() == "2020-01-01T00:00:00Z"

def test_is_data_fresh_with_huge_limit_returns_true():
    assert is_data_fresh(max_age_hours=1000000) is True

def test_is_data_fresh_with_zero_limit_returns_false():
    assert is_data_fresh(max_age_hours=0) is False

def test_is_data_fresh_false_when_25_hours_old(monkeypatch):
    old = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat()
    monkeypatch.setattr(listings, "get_last_updated", lambda: old)
    assert listings.is_data_fresh() is False

def test_tests_use_fixture_not_real_data():
    assert listings.DATA_PATH.parent.name == "fixtures"

def test_default_mode_is_live(monkeypatch):
    monkeypatch.delenv("DATA_MODE", raising=False)
    assert listings.data_mode() == "live"

def test_live_mode_uses_file_timestamp(monkeypatch):
    monkeypatch.setenv("DATA_MODE", "live")
    assert listings.get_last_updated() == listings.load_dataset()["last_updated"]

def test_mock_mode_stamps_load_time(monkeypatch):
    monkeypatch.setenv("DATA_MODE", "mock")
    monkeypatch.setattr(listings, "_mock_stamp", None)
    stamped = datetime.fromisoformat(listings.get_last_updated())
    assert abs((datetime.now(timezone.utc) - stamped).total_seconds()) < 60
    assert listings.is_data_fresh()

def test_mock_mode_refuses_non_mock_source(monkeypatch):
    monkeypatch.setenv("DATA_MODE", "mock")
    monkeypatch.setattr(listings, "_mock_stamp", None)
    monkeypatch.setattr(listings, "load_dataset",
                        lambda: {"source": "rein", "last_updated": "2026-11-27T02:00:00+00:00", "listings": []})
    with pytest.raises(RuntimeError):
        listings.get_last_updated()

ROOT = Path(__file__).resolve().parent.parent
MARKERS = ("Example", "Demo", "Sample")

@pytest.mark.parametrize("rel", ["data/listings.json", "tests/fixtures/listings.json"])
def test_every_mock_address_is_fictional(rel):
    dataset = json.loads((ROOT / rel).read_text())
    assert dataset["source"] == "mock"
    for listing in dataset["listings"]:
        assert any(m in listing["address"] for m in MARKERS), listing["id"]