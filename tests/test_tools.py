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