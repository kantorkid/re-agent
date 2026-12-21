"""Mock listing generator. Pure functions: no AWS, no network, no model calls.

Each run takes the previous dataset and returns the next one:
  - active -> pending -> sold; a pending sale can fall through; sold listings drop off after 3 days
  - small price changes on some active listings
  - 1-3 new fictional listings rotate in
  - every example prompt on the chat page keeps enough active matches
Nothing is returned unless validate() passes, so a bad run can never replace good data.
"""
import copy
import re
from datetime import datetime, timedelta

PHOTO_RANGES = {                     # photo pool in the portfolio repo: assets/listing-photos/pNN.jpg
    "single_family": range(1, 19),
    "townhouse": range(19, 25),
    "condo": range(25, 31),
}

CITIES = {
    "Virginia Beach": {"prefix": "VB", "zips": ["23451", "23454", "23456", "23462"], "per_sqft": 230},
    "Norfolk":        {"prefix": "NF", "zips": ["23503", "23505", "23508", "23517"], "per_sqft": 210},
    "Chesapeake":     {"prefix": "CH", "zips": ["23320", "23322", "23323"],          "per_sqft": 220},
    "Portsmouth":     {"prefix": "PT", "zips": ["23701", "23703", "23704"],          "per_sqft": 150},
}

# Street names that are obviously placeholders, so no generated address can match a real home.
STREET_WORDS = ("Example", "Sample", "Demo", "Placeholder", "Mock", "Fixture", "Prototype", "Template")
STREET_TYPES = ("Ln", "St", "Ave", "Ct", "Way", "Blvd", "Pkwy", "Dr", "Rd", "Cir")
ADDRESS_RE = re.compile(r"^\d{1,5} (%s) (%s)( Unit \d{1,4})?$" % ("|".join(STREET_WORDS), "|".join(STREET_TYPES)))

# Descriptions are assembled only from property facts. Never who lives nearby or who should buy.
FEATURES = (
    "updated kitchen with quartz counters", "new HVAC installed in 2024", "fenced backyard",
    "attached two-car garage", "hardwood floors throughout", "screened porch", "open floor plan",
    "primary suite with walk-in closet", "new roof in 2023", "energy-efficient windows",
    "finished bonus room", "covered patio", "laundry room on the main level", "freshly painted interior",
)
STYLES = {"single_family": ("Ranch-style home", "Two-story home", "Cape Cod home", "Split-level home"),
          "townhouse": ("End-unit townhouse", "Two-level townhouse"),
          "condo": ("Condo", "Top-floor condo", "Garden-level condo")}

# Fair housing: wording that describes people or neighborhoods rather than the property.
BANNED = re.compile(
    r"\b(school|schools|family|families|kid|kids|child|children|church|mosque|temple|synagogue|"
    r"safe|safety|crime|neighborhood|quiet|young|retire|retiree|senior|seniors|adult|"
    r"singles|bachelor|exclusive|walking distance|perfect for)\b", re.I)

STATUSES = {"active", "pending", "sold"}
SOLD_TTL = timedelta(days=3)
MAX_ACTIVE = 20

# Must match the example buttons in src/static/index.html: (city, max_price, min_beds, min_active).
CHIP_RULES = (
    ("Virginia Beach", 600_000, None, 2),
    ("Chesapeake", None, 4, 1),
    ("Portsmouth", 300_000, None, 2),
)


def chip_matches(listings, city, max_price=None, min_beds=None):
    return [l for l in listings if l["city"] == city and l["status"] == "active"
            and (max_price is None or l["price"] <= max_price)
            and (min_beds is None or l["beds"] >= min_beds)]


def photo_for(listing):
    pool = PHOTO_RANGES.get(listing["property_type"], PHOTO_RANGES["single_family"])
    n = pool[sum(map(ord, listing["id"])) % len(pool)]          # stable per listing id
    return f"p{n:02d}.jpg"


def validate(dataset):
    """Raise ValueError on anything that must never be published."""
    if dataset.get("source") != "mock":
        raise ValueError("source must be 'mock'")
    datetime.fromisoformat(dataset["last_updated"])
    ids = [l["id"] for l in dataset["listings"]]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate listing ids")
    for l in dataset["listings"]:
        if not ADDRESS_RE.match(l["address"]):
            raise ValueError(f"{l['id']}: address is not an obvious placeholder")
        if l["city"] not in CITIES or l["status"] not in STATUSES:
            raise ValueError(f"{l['id']}: unknown city or status")
        if not (50_000 <= l["price"] <= 5_000_000 and 1 <= l["beds"] <= 8 and 400 <= l["sqft"] <= 9000):
            raise ValueError(f"{l['id']}: values out of range")
        if BANNED.search(l["description"]):
            raise ValueError(f"{l['id']}: description has wording about people or neighborhoods")
        if l.get("photo") not in {f"p{n:02d}.jpg" for r in PHOTO_RANGES.values() for n in r}:
            raise ValueError(f"{l['id']}: photo not in pool")
    for city, max_price, min_beds, need in CHIP_RULES:
        if len(chip_matches(dataset["listings"], city, max_price, min_beds)) < need:
            raise ValueError(f"example prompt for {city} would come back empty")
    return dataset


def _next_id(listings, retired, city):
    prefix = CITIES[city]["prefix"]
    used = [int(i.split("-")[1]) for i in [l["id"] for l in listings] + list(retired) if i.startswith(prefix + "-")]
    base = {"VB": 1000, "NF": 2000, "CH": 3000, "PT": 4000}[prefix]
    return f"{prefix}-{max(used, default=base) + 1}"


def new_listing(rng, listings, retired, city=None, max_price=None, min_beds=None):
    city = city or rng.choice(list(CITIES))
    info = CITIES[city]
    ptype = rng.choices(list(PHOTO_RANGES), weights=(6, 2, 2))[0]
    beds = max(min_beds or 1, rng.choice({"single_family": (3, 3, 4, 4, 5), "townhouse": (2, 3, 3), "condo": (1, 2, 2)}[ptype]))
    sqft = rng.randint(550, 800) + beds * rng.randint(320, 480)
    price = round(sqft * info["per_sqft"] * rng.uniform(0.9, 1.15), -3)
    if max_price is not None and price > max_price:
        price = round(max_price * rng.uniform(0.75, 0.95), -3)
        sqft = min(sqft, int(price / info["per_sqft"]))
    l = {
        "id": _next_id(listings, retired, city),
        "address": f"{rng.randint(100, 9899)} {rng.choice(STREET_WORDS)} {rng.choice(STREET_TYPES)}"
                   + (f" Unit {rng.randint(101, 1499)}" if ptype == "condo" else ""),
        "city": city,
        "zip": rng.choice(info["zips"]),
        "price": int(price),
        "beds": beds,
        "baths": min(beds, rng.choice((1, 1.5, 2, 2, 2.5, 3))),
        "sqft": max(sqft, 450),
        "property_type": ptype,
        "status": "active",
        "year_built": rng.randint(1955, 2024),
        "description": f"{rng.choice(STYLES[ptype])} with " + ", ".join(rng.sample(FEATURES, 3)) + ".",
    }
    l["photo"] = photo_for(l)
    return l


def evolve(dataset, now, rng):
    """Return the next dataset. Never mutates the input."""
    listings = copy.deepcopy(dataset["listings"])
    retired = set(dataset.get("retired_ids", []))
    out = []
    for l in listings:
        l.setdefault("photo", photo_for(l))
        if l["status"] == "active":
            if rng.random() < 0.12:
                l["status"] = "pending"
            elif rng.random() < 0.15:
                l["price"] = int(round(l["price"] * rng.uniform(0.96, 1.02), -3))
        elif l["status"] == "pending":
            r = rng.random()
            if r < 0.5:
                l["status"], l["sold_at"] = "sold", now.isoformat()
            elif r < 0.6:
                l["status"] = "active"                      # sale fell through
        elif l["status"] == "sold":
            sold_at = datetime.fromisoformat(l.get("sold_at") or now.isoformat())
            l.setdefault("sold_at", sold_at.isoformat())
            if now - sold_at > SOLD_TTL:
                retired.add(l["id"])
                continue
        out.append(l)

    active = sum(l["status"] == "active" for l in out)
    for _ in range(rng.randint(1, 3)):
        if active >= MAX_ACTIVE:
            break
        out.append(new_listing(rng, out, retired))
        active += 1
    for city, max_price, min_beds, need in CHIP_RULES:       # keep every example prompt useful
        while len(chip_matches(out, city, max_price, min_beds)) < need:
            out.append(new_listing(rng, out, retired, city, max_price, min_beds))

    return validate({"source": "mock", "generator": "mockgen", "last_updated": now.isoformat(),
                     "retired_ids": sorted(retired), "listings": out})
