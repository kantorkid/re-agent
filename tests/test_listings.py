from src.listings import load_listings, get_listing, search_listings


def test_load_listings_returns_all_14():
    assert len(load_listings()) == 14

def test_get_listing_finds_vb1001():
    assert get_listing("VB-1001")["address"] == "2412 Seaboard Ave"

def test_get_listing_return_None():
    assert get_listing("asdkflj") is None

def test_search_listing_Norfolk_returns_3_listings():
    assert len(search_listings("Norfolk")) == 3

def test_search_listing_Atlanta_returns_None():
    assert search_listings("Atlanta") is None
