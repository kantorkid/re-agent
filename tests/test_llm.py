from types import SimpleNamespace
from src.llm import get_text

def test_get_text_returns_text_block():
    fake = SimpleNamespace(content=[
        SimpleNamespace(type="text", text="Hello"),
    ])
    assert get_text(fake) == "Hello"

def test_get_text_returns_none_for_thinking_only():
    fake = SimpleNamespace(content=[
        SimpleNamespace(type="thinking"),
    ])
    assert get_text(fake) is None

def test_get_text_skips_thinking_and_returns_text():
    fake = SimpleNamespace(content=[
        SimpleNamespace(type="thinking", text="Hello"),
        SimpleNamespace(type="text", text="Hi"),
    ])
    assert get_text(fake) == "Hi"