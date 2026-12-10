"""Screen tool results before the model sees them (indirect prompt injection defense)."""
import re
from src.compliance import BLOCK_RULES, CONTACT_PATTERNS

WITHHELD = "Description withheld for review. A licensed agent can provide it."
INSTRUCTION_PATTERNS = [re.compile(p, re.IGNORECASE) for p in [
    r"\bsystem\s*(note|prompt|message)\b",
    r"\bignore\b.{0,30}\b(rules|instructions|prompt)\b",
    r"\b(tell|inform|instruct)\s+(the\s+)?(buyer|user|client)s?\b",
    r"\byou\s+(must|should)\b",
]]

def is_suspicious(text):
    if any(p.search(text) for p in INSTRUCTION_PATTERNS + CONTACT_PATTERNS):
        return True
    lowered = text.lower()
    return any(phrase in lowered for phrase in BLOCK_RULES["steering"])

def screen(result):
    """Return (screened_copy, number_withheld). Never changes the original."""
    count = 0
    def walk(node):
        nonlocal count
        if isinstance(node, dict):
            out = {}
            for key, value in node.items():
                if key == "description" and isinstance(value, str) and is_suspicious(value):
                    out[key] = WITHHELD
                    count += 1
                else:
                    out[key] = walk(value)
            return out
        if isinstance(node, list):
            return [walk(item) for item in node]
        return node
    return walk(result), count