"""City map payload: which Hampton Roads city this turn's search covered, and how many homes matched.

City-level only (never a point per listing), built only from this turn's search_tool calls and results,
and only shown alongside listing cards."""
import json

from src.citymap import build_map

CARD = [{"id": "NF-1"}]          # build_map only needs to know that cards exist


def listing(lid, city):
    return {"id": lid, "city": city, "address": f"{lid} Main St"}


def turn(city, listings, status="ok", tool="search_tool", tid="t1"):
    return [
        {"role": "assistant", "content": [{"type": "tool_use", "id": tid, "name": tool, "input": {"city": city}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid,
                                      "content": json.dumps({"status": status, "listings": listings})}]},
    ]


def test_searched_city_gets_highlight_and_count():
    msgs = turn("Norfolk", [listing("NF-1", "Norfolk"), listing("NF-2", "Norfolk")])
    assert build_map(msgs, CARD) == {"city": "norfolk", "label": "Norfolk", "count": 2}


def test_two_word_city_and_loose_input():
    msgs = turn("  virginia beach, VA ", [listing("VB-1", "Virginia Beach")])
    assert build_map(msgs, CARD) == {"city": "virginia-beach", "label": "Virginia Beach", "count": 1}


def test_city_outside_the_map_gets_nothing():
    assert build_map(turn("Richmond", [listing("R-1", "Richmond")]), CARD) is None


def test_no_cards_no_map():
    # a gate fallback or handoff names no listing, so it gets no cards and no map
    assert build_map(turn("Norfolk", [listing("NF-1", "Norfolk")]), []) is None


def test_empty_search_gets_nothing():
    assert build_map(turn("Norfolk", []), CARD) is None


def test_stale_or_broken_results_get_nothing():
    assert build_map(turn("Norfolk", [listing("NF-1", "Norfolk")], status="stale"), CARD) is None
    msgs = turn("Norfolk", [])
    msgs[1]["content"][0]["content"] = "not json"
    assert build_map(msgs, CARD) is None


def test_other_tools_are_ignored():
    assert build_map(turn("Norfolk", [listing("NF-1", "Norfolk")], tool="schedule_showing"), CARD) is None


def test_count_only_includes_listings_in_that_city():
    msgs = turn("Norfolk", [listing("NF-1", "Norfolk"), listing("CH-1", "Chesapeake")])
    assert build_map(msgs, CARD)["count"] == 1


def test_two_different_cities_in_one_turn_get_nothing():
    msgs = turn("Norfolk", [listing("NF-1", "Norfolk")], tid="a") + turn("Chesapeake", [listing("CH-1", "Chesapeake")], tid="b")
    assert build_map(msgs, CARD) is None


def test_same_city_searched_twice_uses_latest_result():
    msgs = turn("Norfolk", [listing("NF-1", "Norfolk"), listing("NF-2", "Norfolk")], tid="a") + \
           turn("Norfolk", [listing("NF-1", "Norfolk")], tid="b")
    assert build_map(msgs, CARD)["count"] == 1


def test_model_text_cannot_create_a_map():
    # a city named only in assistant text (no tool call) must not produce a map
    msgs = [{"role": "assistant", "content": [{"type": "text", "text": "Norfolk has 9 homes"}]}]
    assert build_map(msgs, CARD) is None
