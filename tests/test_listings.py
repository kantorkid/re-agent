from src.listings import load_listings, get_listing, search_listings, get_last_updated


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

def test_get_last_updated():
    assert get_last_updated() == "2026-11-27T02:00:00Z"

