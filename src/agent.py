import json
from src.llm import ask, get_text
from src.dispatcher import run_tool
from src.prescreen import prescreen
from pathlib import Path
from src.audit import log_event
from src.compliance import check_hard_rules
from src.screen import screen
from src.classifier import classify_reply
from src.offtopic import is_off_topic, OFF_TOPIC_REPLY


KILLSWITCH_PATH = Path(__file__).resolve().parent.parent / "KILLSWITCH"
OFFLINE_MESSAGE = "The assistant is offline right now. A licensed agent will follow up with you."

def killswitch_on():
    return KILLSWITCH_PATH.exists()

ESCALATE_MESSAGE = ("That's a question for a licensed agent. If you share your name "
                    "and an email or phone number, an agent will follow up.")

MAX_TURNS = 10
HANDOFF = "I can't answer that right now. A licensed agent will follow up with you."

def run_agent(messages):
    if killswitch_on():
        log_event("killswitch_block", stage="start")
        return OFFLINE_MESSAGE

    user_text = messages[-1]["content"]

    pre = prescreen(messages[-1]["content"])
    if pre["status"] == "escalate":
        log_event("prescreen_escalate", category=pre["category"])
        return ESCALATE_MESSAGE

    if is_off_topic(user_text):
        log_event("off_topic")
        return OFF_TOPIC_REPLY

    for turn in range(MAX_TURNS):
        if killswitch_on():
            log_event("killswitch_block", stage="mid_run", turn=turn)
            return OFFLINE_MESSAGE
        try:
            response = ask(messages)
        except Exception as error:
            log_event("handoff", reason="api_error", error=type(error).__name__)
            return HANDOFF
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
        else:
            text = get_text(response)
            if text is None:
                log_event("handoff", reason="no_usable_reply", stop_reason=response.stop_reason)
                return HANDOFF
            gate = check_hard_rules(text)
            if gate["status"] == "pass":
                gate = classify_reply(text)
            if gate["status"] == "block":
                log_event("compliance_block", rule=gate["rule"])
                return HANDOFF
            log_event("reply", turns=turn + 1)
            return text
    log_event("handoff", reason="max_turns")
    return HANDOFF

    


