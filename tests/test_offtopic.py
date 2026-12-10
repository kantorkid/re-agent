from src.offtopic import is_off_topic


def test_git_command_is_off_topic():
    assert is_off_topic("git commit -m 'Add gate'")


def test_pytest_command_is_off_topic():
    assert is_off_topic("pytest -q")


def test_traceback_is_off_topic():
    assert is_off_topic("Traceback (most recent call last):\n  File 'agent.py', line 53")


def test_code_fence_is_off_topic():
    assert is_off_topic("```python\nprint('hi')\n```")


def test_terminal_prompt_paste_is_off_topic():
    assert is_off_topic("((.venv) ) ➜  re-agent git:(main) pytest -q")


def test_listing_question_is_on_topic():
    assert not is_off_topic("Show me 3 bedroom homes in Norfolk under $400,000")


def test_short_follow_up_is_on_topic():
    assert not is_off_topic("yes")


def test_contact_info_is_on_topic():
    assert not is_off_topic("Jake, test@example.com")


def test_cat_friendly_question_is_on_topic():
    assert not is_off_topic("cat friendly homes in Chesapeake?")