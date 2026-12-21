"""Greeting, examples and send behaviour of the chat page (src/static/index.html)."""
import re
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "src" / "static" / "index.html").read_text()


def examples():
    return re.findall(r"<button[^>]*data-example[^>]*>([^<]+)<", HTML)


def test_greeting_is_static_html():
    # Greeting and examples are in the page itself: no API call, no tokens, instant.
    assert "Ask me about homes for sale in Hampton Roads" in HTML
    assert len(examples()) >= 3


def test_page_calls_only_session_and_chat():
    # Nothing else may hit the backend (e.g. a model-written greeting on every page view).
    assert sorted(re.findall(r'fetch\(\s*BASE\s*\+\s*"([^"]+)"', HTML)) == ["/chat", "/session"]
    assert HTML.count("fetch(") == 2


def test_messages_wait_for_session():
    # A message typed during a cold start must wait for the session, not be silently dropped.
    assert "await sessionReady" in HTML
    assert "!sessionId) return" not in HTML


def test_examples_avoid_protected_traits():
    # Fair housing: suggested prompts describe the property and price only, never who lives nearby.
    banned = ("school", "family", "families", "kid", "church", "safe", "neighborhood",
              "young", "retire", "quiet", "people")
    found = examples()
    assert found and not any(b in e.lower() for e in found for b in banned)


def test_ai_disclosure_visible():
    assert "AI-generated" in HTML
