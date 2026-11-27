from src.listings import get_last_updated, search_listings, is_data_fresh

def search_tool(city, max_price=None, min_beds=None):
    if not is_data_fresh():
        return {"status": "unavailable", "message": "Listings are temporarily unavailable. A human real estate agent will follow up."}

    results = search_listings(city, max_price, min_beds)
    return {"status": "ok", "as_of": get_last_updated(), "listings": results}


