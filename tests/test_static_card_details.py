"""Chat page: listing cards open a details panel; actions send only fixed sentences with a validated listing ID."""
import re
from pathlib import Path

PAGE = (Path(__file__).resolve().parents[1] / "src" / "static" / "index.html").read_text()


def _fn(name):
    m = re.search(r"function " + name + r"\(c, row\) \{(.*?)\n  \}", PAGE, re.S)
    assert m, f"{name} missing"
    return m.group(1)


def test_cards_open_with_mouse_and_keyboard():
    assert 'card.setAttribute("role", "button")' in PAGE and "card.tabIndex = 0" in PAGE
    assert 'e.key === "Enter"' in PAGE and "showDetail(c, row)" in PAGE


def test_detail_panel_has_three_actions():
    body = _fn("showDetail")
    for label in ("Request a showing", "Get alerts for similar homes", "Back"):
        assert f'"{label}"' in body


def test_actions_send_fixed_sentences_with_a_validated_id():
    body = _fn("showDetail")
    assert "ID_OK.test(c.id)" in body and "showing.disabled = alerts.disabled = !ok" in body
    sends = re.findall(r"send\((.*?)\);", body)
    assert sends == ['"I\'d like to request a showing for " + c.id + "."',
                     '"I\'d like alerts for homes similar to " + c.id + "."']


def test_description_is_rendered_as_text():
    assert 'el("p", "detail-desc", c.description)' in _fn("showDetail")


def test_detail_carries_disclaimer():
    assert "Information deemed reliable but not guaranteed." in _fn("showDetail")
