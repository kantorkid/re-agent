"""Short replies: the cards carry the homes, so they must not depend on the reply naming them,
but they must still only appear next to a reply the compliance gate approved."""
import json

from fastapi.testclient import TestClient

from src import agent, web
from src.asof import format_as_of
from src.cards import build_cards
from src.ratelimit import MemoryRateLimiter
from src.sessions import MemorySessionStore
from src.system_prompt import SYSTEM_PROMPT

NF1 = {"id": "NF-2001", "address": "10 Example Ave", "city": "Norfolk", "zip": "23505", "price": 300000,
       "beds": 3, "baths": 2, "sqft": 1500, "property_type": "Single Family", "year_built": 1990,
       "status": "active", "photo": "p01.jpg", "description": "Bright kitchen."}
NF2 = dict(NF1, id="NF-2002", address="12 Example Ave")
CH1 = dict(NF1, id="CH-3001", address="30 Example Rd", city="Chesapeake")
SHORT = "I found 2 active listings in Norfolk. Information deemed reliable but not guaranteed."


def search(call_id, city, listings, status="ok"):
    return [
        {"role": "assistant", "content": [{"type": "tool_use", "id": call_id, "name": "search_tool", "input": {"city": city}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call_id,
                                      "content": json.dumps({"status": status, "listings": listings})}]},
    ]


def test_approved_reply_gets_cards_without_naming_listings():
    assert [c["id"] for c in build_cards(search("t1", "Norfolk", [NF1, NF2]), True)] == ["NF-2001", "NF-2002"]


def test_unapproved_reply_gets_no_cards():
    assert build_cards(search("t1", "Norfolk", [NF1, NF2]), False) == []


def test_latest_search_wins():
    turn = search("t1", "Norfolk", [NF1, NF2]) + search("t2", "Chesapeake", [CH1])
    assert [c["id"] for c in build_cards(turn, True)] == ["CH-3001"]


def test_failed_search_gives_no_cards():
    assert build_cards(search("t1", "Norfolk", [NF1], status="stale"), True) == []


def test_gate_pass_marks_reply_approved(monkeypatch):
    monkeypatch.setattr(agent, "check_hard_rules", lambda text: {"status": "pass"})
    monkeypatch.setattr(agent, "classify_reply", lambda text: {"status": "pass"})
    assert agent.gate_reply({"draft": SHORT, "turn": 1})["approved"] is True


def test_gate_block_is_not_approved(monkeypatch):
    monkeypatch.setattr(agent, "check_hard_rules", lambda text: {"status": "block", "rule": "test_rule"})
    result = agent.gate_reply({"draft": SHORT, "turn": 1})
    assert result.get("approved") is not True and result["reply"] != SHORT


def test_blocked_turn_shows_no_cards_or_map(monkeypatch):
    monkeypatch.setattr(web, "LIMITER", MemoryRateLimiter())
    monkeypatch.setattr(web, "STORE", MemorySessionStore())
    monkeypatch.setattr(web, "SESSIONS_PER_HOUR", 1000)
    monkeypatch.setattr(web, "CHATS_PER_MINUTE", 1000)

    def blocked_turn(messages):
        messages.extend(search("t1", "Norfolk", [NF1, NF2]))
        return {"reply": agent.HANDOFF, "approved": False}

    monkeypatch.setattr(web, "run_turn", blocked_turn)
    client = TestClient(web.app)
    sid = client.post("/session").json()["session_id"]
    body = client.post("/chat", json={"session_id": sid, "message": "Homes in Norfolk"}).json()
    assert body["cards"] == [] and body["map"] is None


def test_as_of_is_readable_utc():
    assert format_as_of("2026-12-22T10:01:00+00:00") == "December 22, 2026 at 10:01 AM UTC"
    assert format_as_of("2026-12-22T05:01:00-05:00") == "December 22, 2026 at 10:01 AM UTC"


def test_as_of_midnight_hour_is_twelve():
    assert format_as_of("2026-12-22T00:05:00Z") == "December 22, 2026 at 12:05 AM UTC"


def test_as_of_bad_input_is_none():
    assert format_as_of("not a date") is None and format_as_of(None) is None


def test_prompt_asks_for_short_reply_with_disclaimer():
    assert "Do not list the homes" in SYSTEM_PROMPT
    assert "as_of_display" in SYSTEM_PROMPT
    assert "Information deemed reliable but not guaranteed." in SYSTEM_PROMPT


def test_prompt_no_longer_asks_to_quote_descriptions():
    assert "Quote each listing description" not in SYSTEM_PROMPT


def test_prompt_puts_each_summary_sentence_in_its_own_paragraph():
    import re
    sentences = [r"I found N active listings in City\.", r"The data was last updated <as_of_display>\.",
                 r"I can request a showing for any of these, or save your contact information so a licensed agent can follow up\.",
                 r"Information deemed reliable but not guaranteed\."]
    assert re.search(r"\n\s*\n\s*".join(sentences), SYSTEM_PROMPT), "summary sentences must be separated by blank lines"
