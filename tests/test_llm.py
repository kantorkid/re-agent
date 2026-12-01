from types import SimpleNamespace
from src.llm import get_text

def test_get_text_returns_text_block():
    fake = SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text="Hello")],
    )
    assert get_text(fake) == "Hello"

def test_get_text_returns_none_for_thinking_only():
    fake = SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="thinking"),
    ])
    assert get_text(fake) is None

def test_get_text_skips_thinking_and_returns_text():
    fake = SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="thinking", text="Hello"),
        SimpleNamespace(type="text", text="Hi"),
    ])
    assert get_text(fake) == "Hi"

def test_get_text_returns_none_when_cut_off():
    fake = SimpleNamespace(
        stop_reason="max_tokens",
        content=[SimpleNamespace(type="text", text="This home is a great fit, though")],
    )
    assert get_text(fake) is None

def test_get_text_returns_none_for_unexpected_stop_reason():
    fake = SimpleNamespace(
        stop_reason="something_new",
        content=[SimpleNamespace(type="text", text="Unreviewed reply")],
    )
    assert get_text(fake) is None