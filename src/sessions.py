"""Conversation history storage. Memory store for dev and tests; a DynamoDB store
with the same three methods will back the Lambda deploy."""
import copy
import uuid


class MemorySessionStore:
    def __init__(self):
        self._data = {}

    def create(self):
        sid = str(uuid.uuid4())
        self._data[sid] = []
        return sid

    def get(self, sid):
        messages = self._data.get(sid)
        return None if messages is None else copy.deepcopy(messages)

    def save(self, sid, messages):
        self._data[sid] = copy.deepcopy(messages)