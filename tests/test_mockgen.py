"""Mock listing generator: rotation, invariants, and what must never be published."""
import copy
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from src import mockgen

SEED = json.loads((Path(__file__).resolve().parent.parent / "data" / "listings.json").read_text())
T0 = datetime(2026, 12, 22, 0, 0, tzinfo=timezone.utc)


def run(days=30, seed=1):
    """Simulate a 12-hour schedule; yield every dataset produced."""
    rng, ds = random.Random(seed), SEED
    for i in range(days * 2):
        ds = mockgen.evolve(ds, T0 + timedelta(hours=12 * i), rng)
        yield ds


def bad(**changes):
    ds = mockgen.evolve(SEED, T0, random.Random(0))
    ds = copy.deepcopy(ds)
    ds["listings"][0].update(changes)
    return ds


def test_first_run_is_valid_and_stamped_now():
    ds = mockgen.evolve(SEED, T0, random.Random(0))
    assert ds["source"] == "mock" and ds["last_updated"] == T0.isoformat()
    assert all("photo" in l for l in ds["listings"])


def test_thirty_days_stay_valid_and_example_prompts_always_match():
    for ds in run():
        mockgen.validate(ds)                      # raises on any violation
        for city, price, beds, need in mockgen.CHIP_RULES:
            assert len(mockgen.chip_matches(ds["listings"], city, price, beds)) >= need


def test_listings_rotate_sell_and_reprice():
    seen_sold, prices = False, {}
    changed = False
    for ds in run():
        for l in ds["listings"]:
            seen_sold |= l["status"] == "sold"
            if l["id"] in prices and prices[l["id"]] != l["price"]:
                changed = True
            prices[l["id"]] = l["price"]
    seed_ids = {l["id"] for l in SEED["listings"]}
    final_ids = {l["id"] for l in ds["listings"]}
    assert seen_sold and changed
    assert final_ids - seed_ids, "no new listings rotated in"
    assert seed_ids - final_ids, "no listings ever dropped off"


def test_retired_ids_are_never_reused():
    retired_ever = set()
    for ds in run():
        ids = {l["id"] for l in ds["listings"]}
        assert not (ids & retired_ever)
        retired_ever |= set(ds["retired_ids"])


def test_active_count_stays_bounded():
    for ds in run():
        assert sum(l["status"] == "active" for l in ds["listings"]) <= mockgen.MAX_ACTIVE + len(mockgen.CHIP_RULES) * 2


def test_input_is_not_mutated():
    before = copy.deepcopy(SEED)
    mockgen.evolve(SEED, T0, random.Random(0))
    assert SEED == before


@pytest.mark.parametrize("changes, why", [
    ({"description": "Great schools nearby, perfect for families."}, "people or neighborhoods"),
    ({"description": "Quiet, safe neighborhood."}, "people or neighborhoods"),
    ({"address": "123 Main St"}, "placeholder"),
    ({"photo": "https://example.com/x.jpg"}, "photo"),
    ({"price": 1}, "out of range"),
])
def test_validate_rejects_what_must_never_ship(changes, why):
    with pytest.raises(ValueError, match=why):
        mockgen.validate(bad(**changes))


def test_validate_rejects_non_mock_source():
    ds = mockgen.evolve(SEED, T0, random.Random(0))
    with pytest.raises(ValueError, match="mock"):
        mockgen.validate(dict(ds, source="rein"))


def test_validate_rejects_empty_example_prompt():
    ds = copy.deepcopy(mockgen.evolve(SEED, T0, random.Random(0)))
    for l in ds["listings"]:
        if l["city"] == "Chesapeake":
            l["status"] = "sold"
    with pytest.raises(ValueError, match="Chesapeake"):
        mockgen.validate(ds)


def test_chip_rules_match_the_chat_page():
    page = (Path(__file__).resolve().parent.parent / "src" / "static" / "index.html").read_text()
    for city, *_ in mockgen.CHIP_RULES:
        assert city in page


@pytest.mark.parametrize("text, ok", [
    ("Interior townhouse with a deck. Community pool access.", True),   # amenity: describes the property
    ("Great family-friendly community.", False),                         # describes the people
])
def test_amenity_wording_allowed_people_wording_blocked(text, ok):
    ds = copy.deepcopy(mockgen.evolve(SEED, T0, random.Random(0)))
    ds["listings"][0]["description"] = text
    if ok:
        mockgen.validate(ds)
    else:
        with pytest.raises(ValueError, match="people or neighborhoods"):
            mockgen.validate(ds)


def test_generated_file_is_marked_so_its_real_timestamp_is_used():
    assert mockgen.evolve(SEED, T0, random.Random(0))["generator"] == "mockgen"


import csv
from pathlib import Path

PORTFOLIO_PHOTOS = Path.home() / "Projects/jakekantor.io/assets/listing-photos"


def test_photo_pool_is_exactly_the_published_set():
    assert sorted(n for r in mockgen.PHOTO_RANGES.values() for n in r) == list(range(1, 28))


def test_photo_types_match_provenance():
    path = PORTFOLIO_PHOTOS / "PROVENANCE.csv"
    if not path.exists():
        pytest.skip("portfolio repo not checked out next to this one")
    rows = list(csv.DictReader(open(path)))
    assert all(int(r["file"][1:3]) in mockgen.PHOTO_RANGES[r["type"]] for r in rows)
    assert len(rows) == sum(len(r) for r in mockgen.PHOTO_RANGES.values())


import json


def test_bundled_listings_use_pool_photos():
    data = json.loads((Path(__file__).resolve().parent.parent / "data" / "listings.json").read_text())
    pool = {f"p{n:02d}.jpg" for r in mockgen.PHOTO_RANGES.values() for n in r}
    assert all(l.get("photo") in pool for l in data["listings"])


import json


def test_bundled_listings_use_pool_photos():
    data = json.loads((Path(__file__).resolve().parent.parent / "data" / "listings.json").read_text())
    pool = {f"p{n:02d}.jpg" for r in mockgen.PHOTO_RANGES.values() for n in r}
    assert all(l.get("photo") in pool for l in data["listings"])
