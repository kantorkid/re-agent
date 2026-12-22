from src.asof import format_as_of
from src.listings import get_last_updated, search_listings, is_data_fresh, get_listing
from src.leads import save_lead

# Shared response returned by any tool when listing data is stale.
STALE_RESPONSE = {"status": "unavailable", "message": "Listings are temporarily unavailable. A human real estate agent will follow up."}

# Search Listings
def search_tool(city, max_price=None, min_beds=None):
    if not is_data_fresh():
        return STALE_RESPONSE

    results = search_listings(city, max_price, min_beds)
    as_of = get_last_updated()
    return {"status": "ok", "as_of": as_of, "as_of_display": format_as_of(as_of), "listings": results}

# Schedule Showings
def schedule_showing(listing_id):
    if not is_data_fresh():
        return STALE_RESPONSE
        
    listing = get_listing(listing_id)
    if listing is not None and listing["status"] == "active":
        return {"status": "requested", "message": "A licensed real estate agent will contact you to schedule a showing."}
    return {"status": "unavailable", "message": "This home is not available for showings."}

# Capture leads
def capture_lead(name, email=None, phone=None, note=None):
    if name is None or name =="":
        return {"status": "invalid", "message": "Please provide your name."}

    if len(name) > 100:
        return {"status": "invalid", "message": "Name is too long"}

    if email is None and phone is None:
        return {"status": "invalid", "message": "Please provide your contact information."}

    if email is not None and "@" not in email:
        return {"status": "invalid", "message": "Please provide a valid email address."}

    if phone is not None:
        phone = str(phone)

        for ch in phone:
            if ch.isalpha():
                return {"status": "invalid", "message": "Please provide a valid phone number."}

        digits = ""
        for ch in phone:
            if ch.isdigit():
                digits = digits + ch

        is_ten = len(digits) == 10
        is_eleven_with_1 = len(digits) == 11 and digits[0] == "1"

        if not (is_ten or is_eleven_with_1):
            return {"status": "invalid", "message": "Please provide a valid US phone number."}

    if note is not None and len(note) > 500:
        return {"status": "invalid", "message": "Your note is too long. Please keep it under 500 characters."}

    save_lead(name, email, phone, note)

    return {"status": "captured", "message": "Thanks! A licensed agent will reach out soon."}