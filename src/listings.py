from pathlib import Path
import json

def load_listings():
    data = json.load(open(Path(__file__).parent.parent / "data" / "listings.json"))
    return data

