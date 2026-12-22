"""Listing cards on the chat page: built with DOM calls only, photos only from the pool."""
import re
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "src" / "static" / "index.html").read_text()


def test_no_html_injection_sinks_anywhere():
    for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "srcdoc"):
        assert sink not in HTML


def test_photo_url_only_from_pool_file_name():
    assert 'const PHOTO_BASE = "/assets/listing-photos/";' in HTML
    assert r"const PHOTO_OK = /^p\d{2}\.jpg$/;" in HTML
    assert re.findall(r"\.src\s*=\s*([^;]+);", HTML) == ["PHOTO_BASE + c.photo"]
    assert "PHOTO_OK.test(c.photo)" in HTML


def test_cards_rendered_after_reply_from_server_field():
    assert 'add(d.reply, "agent"); addMap(d.map); addCards(d.cards);' in HTML


def test_photos_labelled_as_stock_not_the_home():
    assert "not the actual homes" in HTML
    assert 'img.alt = "Representative stock photo"' in HTML


def test_card_text_shows_no_description():
    body = HTML[HTML.index("function addCards"):HTML.index("// Start the session now.")]
    assert "description" not in body
