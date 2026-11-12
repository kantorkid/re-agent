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

def search_listings(city):
    matches = []
    listings = load_listings()
    for listing in listings:
        if listing["city"] == city and listing["status"] == "active":
            matches.append(listing)
    return matches





# def search_listings(address_id):
#     address =  get_listing()
#     for address in addresses:
#         if address["address"] == address_id:
#             return address
#     return None