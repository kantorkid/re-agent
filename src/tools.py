from src.listings import get_last_updated, search_listings, is_data_fresh, get_listing

STALE_RESPONSE = {"status": "unavailable", "message": "Listings are temporarily unavailable. A human real estate agent will follow up."}

def search_tool(city, max_price=None, min_beds=None):
    if not is_data_fresh():
        return STALE_RESPONSE

    results = search_listings(city, max_price, min_beds)
    return {"status": "ok", "as_of": get_last_updated(), "listings": results}

def schedule_showing(listing_id):
    if not is_data_fresh():
        return STALE_RESPONSE
        
    listing = get_listing(listing_id)
    if listing is not None and listing["status"] == "active":
        return {"status": "requested", "message": "A licensed real estate agent will contact you to schedule a showing."}
    return {"status": "unavailable", "message": "This home is not available for showings."}
