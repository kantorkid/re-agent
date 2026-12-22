import json
import os
from src.llm import ask, get_text
from src.dispatcher import run_tool
from src.prescreen import prescreen
from pathlib import Path
from src.audit import log_event
from src.screen import screen
from src.classifier import classify_reply
from src.offtopic import is_off_topic, OFF_TOPIC_REPLY
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, START, END
from src.review import open_review
from src.compliance import check_hard_rules, ensure_disclaimer

KILLSWITCH_PATH = Path(__file__).resolve().parent.parent / "KILLSWITCH"
OFFLINE_MESSAGE = "The assistant is offline right now. A licensed agent will follow up with you."
KILLSWITCH_ENV = "RE_AGENT_KILLSWITCH"
KILLSWITCH_OFF_VALUES = {"", "0", "off", "false", "no"}

def killswitch_on():
    # File switch for local runs; env var for Lambda. Any value other than an explicit off counts as ON.
    env_value = os.environ.get(KILLSWITCH_ENV, "").strip().lower()
    return KILLSWITCH_PATH.exists() or env_value not in KILLSWITCH_OFF_VALUES


ESCALATE_MESSAGE = ("That's a question for a licensed agent. If you share your name "
                    "and an email or phone number, an agent will follow up.")

FAIR_HOUSING_MESSAGE = ("I can't describe neighborhoods, schools, safety, or who lives in an area. "
                        "Public sources, such as your local government and school district, can help "
                        "you research an area yourself. I can search listings by city, price, and bedrooms.")

ESCALATION_MESSAGES = {"fair housing": FAIR_HOUSING_MESSAGE}

def escalation_message(category):
    return ESCALATION_MESSAGES.get(category, ESCALATE_MESSAGE)

GATE_FALLBACKS = {"classifier_area_referral": FAIR_HOUSING_MESSAGE}

    
MAX_TURNS = 10
HANDOFF = "I can't answer that right now. A licensed agent will follow up with you."

class AgentState(TypedDict):
    messages: list
    turn: int
    draft: Optional[str]
    reply: Optional[str]
    escalation: Optional[str]
    approved: bool


def entry_checks(state):
    if killswitch_on():
        log_event("killswitch_block", stage="start")
        return {"reply": OFFLINE_MESSAGE}
    user_text = state["messages"][-1]["content"]
    pre = prescreen(user_text)
    if pre["status"] == "escalate":
        log_event("prescreen_escalate", category=pre["category"])
        return {"reply": escalation_message(pre["category"]), "escalation": f"prescreen_{pre['category']}"}    
    if is_off_topic(user_text):
        log_event("off_topic")
        return {"reply": OFF_TOPIC_REPLY}
    return {}

def model_turn(state):
    turn = state["turn"]
    if turn >= MAX_TURNS:
        log_event("handoff", reason="max_turns")
        return {"reply": HANDOFF}
    if killswitch_on():
        log_event("killswitch_block", stage="mid_run", turn=turn)
        return {"reply": OFFLINE_MESSAGE}
    messages = state["messages"]
    try:
        response = ask(messages)
    except Exception as error:
        log_event("handoff", reason="api_error", error=type(error).__name__)
        return {"reply": HANDOFF}
    if response.stop_reason == "tool_use":
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type == "tool_use":
                log_event("tool_call", tool=block.name)
                try:
                    result = run_tool(block.name, block.input)
                except Exception as error:
                    log_event("tool_error", tool=block.name, error=type(error).__name__)
                    result = {"status": "error"}
                result, withheld = screen(result)
                if withheld:
                    log_event("tool_result_screened", tool=block.name, withheld=withheld)
                results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(result),
                })
        messages.append({"role": "user", "content": results})
        return {"messages": messages, "turn": turn + 1}
    text = get_text(response)
    if text is None:
        log_event("handoff", reason="no_usable_reply", stop_reason=response.stop_reason)
        return {"reply": HANDOFF}
    return {"draft": text, "turn": turn + 1}


def gate_reply(state):
    text = ensure_disclaimer(state["draft"])
    verdict = check_hard_rules(text)
    if verdict["status"] == "pass":
        verdict = classify_reply(text)
    if verdict["status"] == "block":
        log_event("compliance_block", rule=verdict["rule"])
        return {"reply": GATE_FALLBACKS.get(verdict["rule"], HANDOFF), "escalation": "gate_block"}
    log_event("reply", turns=state["turn"])
    return {"reply": text, "approved": True}
    
def after_entry(state):
    return END if state.get("reply") else "model_turn"


def after_model(state):
    if state.get("reply"):
        return END
    if state.get("draft") is not None:
        return "gate"
    return "model_turn"


builder = StateGraph(AgentState)
builder.add_node("entry_checks", entry_checks)
builder.add_node("model_turn", model_turn)
builder.add_node("gate", gate_reply)
builder.add_edge(START, "entry_checks")
builder.add_conditional_edges("entry_checks", after_entry, ["model_turn", END])
builder.add_conditional_edges("model_turn", after_model, ["model_turn", "gate", END])
builder.add_edge("gate", END)
GRAPH = builder.compile()


def run_turn(messages):
    """One buyer turn. approved is True only when the compliance gate passed this reply."""
    result = GRAPH.invoke(
        {"messages": messages, "turn": 0, "draft": None, "reply": None, "escalation": None, "approved": False},
        {"recursion_limit": MAX_TURNS * 2 + 10},
    )
    if result["messages"] is not messages:
        messages[:] = result["messages"]
    if result.get("escalation"):
        open_review(result["escalation"])
    return {"reply": result["reply"], "approved": result.get("approved") is True}


def run_agent(messages):
    return run_turn(messages)["reply"]