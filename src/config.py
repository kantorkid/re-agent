import os
from dotenv import load_dotenv

def get_api_key():
    load_dotenv()
    key = os.getenv("ANTHROPIC_API_KEY")
    if key is None or key =="":
        raise RuntimeError("ANTHROPIC_API_KEY is not set. Add it to .env")
    return key