"""The chat page should read as a distinct, framed panel: deeper borders, a little depth,
and a visible focus ring on the message box."""
import re
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "src" / "static" / "index.html").read_text()


def last_rule(selector):
    found = re.findall(r"(?m)^\s*" + re.escape(selector) + r"\s*\{([^}]*)\}", HTML)
    assert found, f"no CSS rule for {selector}"
    return found[-1]  # later rules win in the cascade


def test_chat_log_has_a_pronounced_border_and_depth():
    rule = last_rule("#log")
    assert "2px solid" in rule and "box-shadow" in rule


def test_cards_and_panels_have_deeper_borders():
    assert "2px solid" in last_rule(".card, .city-map, .card-detail")


def test_message_box_shows_a_clear_focus_ring():
    assert "box-shadow" in last_rule("input:focus")
