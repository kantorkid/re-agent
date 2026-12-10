import json
from src.llm import ask, get_text
from src.dispatcher import run_tool
from src.prescreen import prescreen
from pathlib import Path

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
        return OFFLINE_MESSAGE

    screen = prescreen(messages[-1]["content"])
    if screen["status"] == "escalate":
        return ESCALATE_MESSAGE

    for turn in range(MAX_TURNS):
        if killswitch_on():
            return OFFLINE_MESSAGE
        response = ask(messages)

        if response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})
            results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = run_tool(block.name, block.input)
                    results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result),
                    })
            messages.append({"role": "user", "content": results})
        else:
            text = get_text(response)
            if text is None:
                return HANDOFF
            return text

    return HANDOFF