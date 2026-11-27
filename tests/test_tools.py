from src import tools

# TEST SEARCH TOOL
    #Valid

def test_search_tool_returns_ok_when_fresh(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: True)
    result = tools.search_tool("Norfolk")
    assert result["status"] == "ok"
    assert len(result["listings"]) == 3

    # Invalid

def test_search_tool_returns_unavailable_when_stale(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: False)
    result = tools.search_tool("Norfolk")
    assert result["status"] == "unavailable"
    assert "listings" not in result


# TEST SCHEDULE SHOWINGS
    # Valid

def test_schedule_showing_requested_for_active_listing(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: True)
    result = tools.schedule_showing("VB-1001")
    assert result["status"] == "requested"

    # Invalid

def test_schedule_showing_unavailable_when_stale(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: False)
    result = tools.schedule_showing("VB-1001")
    assert result["status"] == "unavailable"

def test_schedule_showing_unavailable_when_pending(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: True)
    result = tools.schedule_showing("VB-1005")
    assert result["status"] == "unavailable"

def test_schedule_showing_unavailable_when_fake_ID(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: True)
    result = tools.schedule_showing("adflkj;as")
    assert result["status"] == "unavailable"

# TEST CAPTURE LEADS
    # Valid

def test_capture_lead_captured_with_name_and_email():
    result = tools.capture_lead("Jake", email="jake@test.com")
    assert result["status"] == "captured"

def test_capture_lead_captured_with_100_char_name():
    result = tools.capture_lead("x" * 100, email="jake@test.com")
    assert result["status"] == "captured"

def test_capture_lead_captured_with_phone_but_no_email():
    result = tools.capture_lead("Jake", email=None, phone="1-800-212-2322")
    assert result["status"] == "captured"

def test_capture_lead_captured_phone_with_10_digits():
    result = tools.capture_lead("Jake", email=None, phone="212-212-2322")
    assert result["status"] == "captured"

def test_capture_lead_captured_US_phone_with_11_digits():
    result = tools.capture_lead("Jake", email=None, phone="1-800-212-2322")
    assert result["status"] == "captured"

    # Invalid

def test_capture_lead_invalid_with_no_name():
    result = tools.capture_lead(None, email="jake@test.com")
    assert result["status"] == "invalid"

def test_capture_lead_invalid__with_long_name():
    result = tools.capture_lead("x" * 101, email="jake@test.com")
    assert result["status"] == "invalid"

def test_capture_lead_invalid_with_no_email_or_phone():
    result = tools.capture_lead("Jake", email=None, phone=None)
    assert result["status"] == "invalid"

def test_capture_lead_invalid_with_no_at_in_email():
    result = tools.capture_lead("Jake", email="jaketest.com", phone="500-382-2312")
    assert result["status"] == "invalid"

def test_capture_lead_invalid_with_letters_in_phone():
    result = tools.capture_lead("Jake", email="jake@test.com", phone="500-CALL-ME")
    assert result["status"] == "invalid"

def test_capture_lead_invalid_due_phone_too_long():
    result = tools.capture_lead("Jake", email="jake@test.com", phone="1-500-323-3422-2")
    assert result["status"] == "invalid"

def test_capture_lead_invalid_due_foreign_phone():
    result = tools.capture_lead("Jake", email="jake@test.com", phone="4-500-323-3422")
    assert result["status"] == "invalid"

def test_capture_lead_invalid_due_phone_too_short():
    result = tools.capture_lead("Jake", email="jake@test.com", phone="50")
    assert result["status"] == "invalid"

def test_capture_lead_captured_with_numeric_phone(): #avoids crash
    result = tools.capture_lead("Jake", email=None, phone=7575551234)
    assert result["status"] == "captured"

def test_capture_lead_invalid_with_long_note():
    result = tools.capture_lead("Jake", email="jake@test.com", phone=None, note="x" * 501)
    assert result["status"] == "invalid"