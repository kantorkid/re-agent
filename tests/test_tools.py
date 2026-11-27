from src import tools

def test_search_tool_returns_unavailable_when_stale(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: False)
    result = tools.search_tool("Norfolk")
    assert result["status"] == "unavailable"
    assert "listings" not in result


def test_search_tool_returns_ok_when_fresh(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: True)
    result = tools.search_tool("Norfolk")
    assert result["status"] == "ok"
    assert len(result["listings"]) == 3

def test_schedule_showing_unavailable_when_stale(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: False)
    result = tools.schedule_showing("VB-1001")
    assert result["status"] == "unavailable"

def test_schedule_showing_requested_for_active_listing(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: True)
    result = tools.schedule_showing("VB-1001")
    assert result["status"] == "requested"

def test_schedule_showing_unavailable_when_pending(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: True)
    result = tools.schedule_showing("VB-1005")
    assert result["status"] == "unavailable"

def test_schedule_showing_unavailable_when_fake_ID(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: True)
    result = tools.schedule_showing("adflkj;as")
    assert result["status"] == "unavailable"