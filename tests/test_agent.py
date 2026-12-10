from types import SimpleNamespace
from src import agent

def text_reply(text):
    return SimpleNamespace(stop_reason="end_turn",
                           content=[SimpleNamespace(type="text", text=text)])

def tool_request():
    return SimpleNamespace(stop_reason="tool_use",
                           content=[SimpleNamespace(type="tool_use", id="t1",
                                                    name="search_tool",
                                                    input={"city": "Norfolk"})])

def test_agent_runs_tool_then_answers(monkeypatch):
    replies = iter([tool_request(), text_reply("Here are 2 homes.")])
    monkeypatch.setattr(agent, "ask", lambda messages: next(replies))
    monkeypatch.setattr(agent, "run_tool", lambda name, tool_input: {"status": "ok"})
    assert agent.run_agent([{"role": "user", "content": "Norfolk homes?"}]) == "Here are 2 homes."

def test_agent_hands_off_after_max_turns(monkeypatch):
    calls = []
    def endless_tools(messages):
        calls.append(1)
        return tool_request()
    monkeypatch.setattr(agent, "ask", endless_tools)
    monkeypatch.setattr(agent, "run_tool", lambda name, tool_input: {"status": "ok"})
    assert agent.run_agent([{"role": "user", "content": "hi"}]) == agent.HANDOFF
    assert len(calls) == agent.MAX_TURNS

def test_agent_hands_off_on_cut_off_reply(monkeypatch):
    cut_off = SimpleNamespace(stop_reason="max_tokens",
                              content=[SimpleNamespace(type="text", text="This home is a")])
    monkeypatch.setattr(agent, "ask", lambda messages: cut_off)
    assert agent.run_agent([{"role": "user", "content": "hi"}]) == agent.HANDOFF

def test_agent_escalates_without_calling_claude(monkeypatch):
    def must_not_run(messages):
        raise AssertionError("Claude was called for a restricted question")
    monkeypatch.setattr(agent, "ask", must_not_run)
    assert agent.run_agent([{"role": "user", "content": "Is it a safe area?"}]) == agent.ESCALATE_MESSAGE

def test_agent_allows_normal_question_through(monkeypatch):
    monkeypatch.setattr(agent, "ask", lambda messages: text_reply("Here are homes."))
    assert agent.run_agent([{"role": "user", "content": "Show me homes in Norfolk"}]) == "Here are homes."