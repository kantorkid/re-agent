import pytest
from src.review import open_review, is_pending, resolve, REVIEW, config_for


def test_review_pauses_until_human_decides():
    rid = open_review("prescreen_fair_housing")
    assert is_pending(rid)


def test_human_reply_is_returned_and_closes_review():
    rid = open_review("gate_block")
    assert resolve(rid, {"action": "reply", "text": "An agent will call you today."}) == "An agent will call you today."
    assert not is_pending(rid)


def test_dismiss_sends_nothing():
    rid = open_review("gate_block")
    assert resolve(rid, {"action": "dismiss"}) is None


def test_unknown_action_fails_closed():
    rid = open_review("gate_block")
    assert resolve(rid, {"action": "send_everything"}) is None


def test_cannot_resolve_twice():
    rid = open_review("gate_block")
    resolve(rid, {"action": "dismiss"})
    with pytest.raises(ValueError):
        resolve(rid, {"action": "reply", "text": "late reply"})


def test_unknown_review_id_rejected():
    with pytest.raises(ValueError):
        resolve("not-a-real-id", {"action": "dismiss"})


def test_review_state_holds_no_conversation():
    rid = open_review("prescreen_fair_housing")
    assert set(REVIEW.get_state(config_for(rid)).values) == {"reason", "reply"}