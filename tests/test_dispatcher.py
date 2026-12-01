from src import tools
from src.dispatcher import run_tool

def test_run_tool_runs_approved_tool(monkeypatch):
    monkeypatch.setattr(tools, "is_data_fresh", lambda: True)
    result = run_tool("search_tool", {"city": "Norfolk", "max_price": 400000})
    assert result["status"] == "ok"
    assert len(result["listings"]) == 2

def test_run_tool_refuses_unknown_tool():
    result = run_tool("delete_all_leads", {})
    assert result["status"] == "error"