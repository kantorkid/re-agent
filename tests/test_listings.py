from src.listings import load_listings, get_listing, search_listings, get_last_updated, is_data_fresh
from datetime import datetime, timezone, timedelta
from src import listings

def test_load_listings_returns_all_14():
    assert len(load_listings()) == 14

def test_get_listing_finds_vb1001():
    assert get_listing("VB-1001")["address"] == "2412 Seaboard Ave"

def test_get_listing_return_pt4003():
    assert get_listing("PT-4003")["address"] == "4412 Victory Blvd"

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