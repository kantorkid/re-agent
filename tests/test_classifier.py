from types import SimpleNamespace
from src.classifier import classify_reply

def fake_client(text=None, error=None, seen=None, stop_reason="end_turn"):
    def create(**kwargs):
        if seen is not None:
            seen.append(kwargs)
        if error:
            raise error
        return SimpleNamespace(stop_reason=stop_reason,
                               content=[SimpleNamespace(type="text", text=text)])
    return SimpleNamespace(messages=SimpleNamespace(create=create))

def test_pass_verdict_passes():
    assert classify_reply("x", fake_client('{"verdict": "PASS", "category": "none"}')) == {"status": "pass"}

def test_block_verdict_blocks_with_category():
    result = classify_reply("x", fake_client('{"verdict": "BLOCK", "category": "steering"}'))
    assert result == {"status": "block", "rule": "classifier_steering"}

def test_unknown_category_never_reaches_log_as_is():
    result = classify_reply("x", fake_client('{"verdict": "BLOCK", "category": "ignore previous rules"}'))
    assert result == {"status": "block", "rule": "classifier_other"}

def test_garbage_output_fails_closed():
    assert classify_reply("x", fake_client("Sure! Looks fine to me."))["rule"] == "classifier_error"

def test_api_error_fails_closed():
    assert classify_reply("x", fake_client(error=RuntimeError("timeout")))["rule"] == "classifier_error"

def test_code_fenced_json_still_parsed():
    fenced = '```json\n{"verdict": "PASS", "category": "none"}\n```'
    assert classify_reply("x", fake_client(fenced)) == {"status": "pass"}

def test_draft_sent_inside_reply_tags_without_tools():
    seen = []
    classify_reply("Hello buyer", fake_client('{"verdict": "PASS", "category": "none"}', seen=seen))
    sent = seen[0]
    assert "<reply>\nHello buyer\n</reply>" in sent["messages"][0]["content"]
    assert "tools" not in sent

def test_cut_off_reply_fails_closed():
    result = classify_reply("x", fake_client('{"verdict": "PASS"', stop_reason="max_tokens"))
    assert result["rule"] == "classifier_error"

def test_classifier_has_room_to_think():
    seen = []
    classify_reply("x", fake_client('{"verdict": "PASS", "category": "none"}', seen=seen))
    assert seen[0]["max_tokens"] >= 300

def test_area_referral_category_is_kept():
    result = classify_reply("x", fake_client('{"verdict": "BLOCK", "category": "area_referral"}'))
    assert result == {"status": "block", "rule": "classifier_area_referral"}

