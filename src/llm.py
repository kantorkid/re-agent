from anthropic import Anthropic
from src.config import get_api_key

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 1024

def ask(messages):
    client = Anthropic(api_key=get_api_key())
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        messages=messages,
    )
    return response
    
def get_text(response):
    if response.stop_reason == "max_tokens":
        return None
    text = ""
    for block in response.content:
        if block.type == "text":
            text = text + block.text
    if text == "":
        return None
    return text

