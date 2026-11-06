from pathlib import Path
import json

def load_listings():
    data = json.load(open(Path(__file__).parent.parent / "data" / "listings.json"))
    return data

def get_listing(listing_id):
    listings = load_listings()
    for listing in listings:
        if listing["id"] == listing_id:
             return listing
    return None
