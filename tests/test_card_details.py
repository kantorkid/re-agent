"""Expanded card details: more property facts and the screened description, nothing else."""
import json

from src.cards import MAX_DESCRIPTION, build_cards
from src.screen import WITHHELD


def turn(listing):
    return [
        {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "search_tool", "input": {"city": "Norfolk"}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1",
                                      "content": json.dumps({"status": "ok", "listings": [listing]})}]},
    ]


BASE = {"id": "NF-2001", "address": "12 Example Ave", "city": "Norfolk", "zip": "23505", "price": 425000, "beds": 4,
        "baths": 2, "sqft": 2100, "property_type": "single_family", "year_built": 1998, "status": "active",
        "photo": "p09.jpg", "description": "Brick ranch with a fenced yard and an updated kitchen."}


def card(**changes):
    return build_cards(turn({**BASE, **changes}), "NF-2001 is available.")[0]


def test_card_carries_detail_facts():
    c = card()
    assert (c["zip"], c["year_built"], c["status"]) == ("23505", 1998, "active")


def test_card_carries_screened_description():
    assert card()["description"] == BASE["description"]


def test_withheld_description_never_reaches_the_buyer():
    assert card(description=WITHHELD)["description"] is None


def test_description_is_capped_and_tidied():
    c = card(description="  word \n\n " + "x" * 1000)
    assert c["description"].startswith("word x") and len(c["description"]) == MAX_DESCRIPTION


def test_non_text_description_is_dropped():
    assert card(description={"html": "<b>hi</b>"})["description"] is None


def test_fields_outside_the_allowlist_are_never_copied():
    c = card(seller_name="Pat Doe", listing_agent="A. Agent", owner_phone="757-555-0100", lockbox="1234")
    assert not {"seller_name", "listing_agent", "owner_phone", "lockbox"} & set(c)
