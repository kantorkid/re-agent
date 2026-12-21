from src.config import make_client
from src.tool_specs import TOOLS
from src.system_prompt import SYSTEM_PROMPT

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 1024

def ask(messages):
    client = make_client()
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        messages=messages,
        tools=TOOLS,
        system=SYSTEM_PROMPT,
    )
    return response

def get_text(response):
    if response.stop_reason != "end_turn":
        return None
    text = ""
    for block in response.content:
        if block.type == "text":
            text = text + block.text
    if text == "":
        return None
    return text