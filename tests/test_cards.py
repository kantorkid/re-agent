import json

import pytest

from src.cards import build_cards, FIELDS, MAX_CARDS

VB1 = {"id": "VB-1001", "address": "2412 Example Ln", "city": "Virginia Beach", "zip": "23456", "price": 389000,
       "beds": 3, "baths": 2, "sqft": 1680, "property_type": "single_family", "status": "active",
       "year_built": 1998, "description": "Ranch-style home with a fenced backyard.", "photo": "p07.jpg"}
VB2 = dict(VB1, id="VB-1003", address="88 Sample Ct", photo=None)


def turn(listings, tool="search_tool", status="ok", tool_id="t1"):
    """One tool round trip as stored in the session: assistant tool_use, then user tool_result."""
    return [
        {"role": "user", "content": "Virginia Beach under $600k"},
        {"role": "assistant", "content": [{"type": "tool_use", "id": tool_id, "name": tool, "input": {}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tool_id,
                                      "content": json.dumps({"status": status, "as_of": "x", "listings": listings})}]},
    ]


def test_cards_for_listings_the_reply_names():
    cards = build_cards(turn([VB1, VB2]), "I found VB-1001 at 2412 Example Ln.")
    assert [c["id"] for c in cards] == ["VB-1001"]


def test_address_alone_counts_as_naming_it():
    assert [c["id"] for c in build_cards(turn([VB1, VB2]), "Take a look at 88 Sample Ct.")] == ["VB-1003"]


def test_cards_carry_property_facts_only():
    (card,) = build_cards(turn([VB1]), "VB-1001")
    assert set(card) == set(FIELDS) | {"photo"}
    assert "description" not in card and "zip" not in card
    assert card["photo"] == "p07.jpg"


@pytest.mark.parametrize("photo", ["https://evil.example/x.jpg", "../p01.jpg", "p1.jpg", "p01.png", 7, "p01.jpg?x=1"])
def test_only_pool_photo_names_pass(photo):
    (card,) = build_cards(turn([dict(VB1, photo=photo)]), "VB-1001")
    assert card["photo"] is None


def test_model_text_alone_never_makes_a_card():
    # The reply names a listing, but no search ran this turn: nothing to show.
    assert build_cards([{"role": "user", "content": "hi"}], "VB-1001 is great") == []


def test_other_tools_never_make_cards():
    assert build_cards(turn([VB1], tool="request_showing"), "VB-1001") == []


def test_stale_or_error_results_make_no_cards():
    assert build_cards(turn([VB1], status="unavailable"), "VB-1001") == []


def test_fallback_and_handoff_replies_get_no_cards():
    from src import agent
    fallbacks = list(agent.GATE_FALLBACKS.values()) + [agent.HANDOFF, agent.OFFLINE_MESSAGE]
    for text in fallbacks:
        assert build_cards(turn([VB1, VB2]), text) == []


def test_tool_use_as_sdk_object_is_understood():
    class Block:
        type, id, name, input = "tool_use", "t9", "search_tool", {}
    msgs = turn([VB1], tool_id="t9")
    msgs[1]["content"] = [Block()]
    assert [c["id"] for c in build_cards(msgs, "VB-1001")] == ["VB-1001"]


def test_garbage_tool_content_is_ignored():
    msgs = turn([VB1])
    msgs[2]["content"][0]["content"] = "not json"
    assert build_cards(msgs, "VB-1001") == []


def test_duplicates_dropped_and_count_capped():
    many = [dict(VB1, id=f"VB-{2000 + i}", address=f"{100 + i} Example Ln") for i in range(10)]
    reply = " ".join(l["id"] for l in many) + " VB-2000"
    cards = build_cards(turn(many + [many[0]]), reply)
    assert len(cards) == MAX_CARDS and len({c["id"] for c in cards}) == MAX_CARDS


def test_chat_returns_cards_from_this_turn_only(monkeypatch):
    from src import web
    from src.sessions import MemorySessionStore
    store = MemorySessionStore()
    monkeypatch.setattr(web, "STORE", store)
    monkeypatch.setattr(web, "enforce", lambda *a, **k: None)

    def fake_agent(messages):
        messages.extend(turn([VB1])[1:])
        return "Found VB-1001."

    monkeypatch.setattr(web, "run_agent", fake_agent)
    sid = store.create()
    first = web.chat(web.ChatIn(session_id=sid, message="Virginia Beach under $600k"), None)
    assert [c["id"] for c in first["cards"]] == ["VB-1001"]

    monkeypatch.setattr(web, "run_agent", lambda messages: "As I said, VB-1001.")
    second = web.chat(web.ChatIn(session_id=sid, message="tell me again"), None)
    assert second["cards"] == []          # last turn's search results don't leak into this turn
