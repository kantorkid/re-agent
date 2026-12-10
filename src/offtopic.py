import re

OFF_TOPIC_REPLY = (
    "I can help with Hampton Roads listings, showing requests, or connecting you "
    "with a licensed agent. What are you looking for?"
)

COMMAND_WORDS = {
    "git", "pip", "pip3", "python", "python3", "pytest", "cd", "ls", "rm",
    "sudo", "npm", "brew", "curl", "chmod", "mkdir", "grep",
}

CODE_PATTERNS = re.compile(
    r"```|Traceback \(most recent call last\)|➜|\(\.venv\)|^\s*\$\s",
    re.MULTILINE,
)


def is_off_topic(text):
    stripped = text.strip()
    if not stripped:
        return False
    if stripped.split()[0] in COMMAND_WORDS:
        return True
    return bool(CODE_PATTERNS.search(stripped))