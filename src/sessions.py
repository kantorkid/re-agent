"""Conversation history storage. Memory store for dev and tests; a DynamoDB store
with the same three methods will back the Lambda deploy."""
import copy
import uuid
import json
import time

SESSION_TTL_SECONDS = 24 * 3600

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

class DynamoSessionStore:
    """Same contract as MemorySessionStore. History is stored as a JSON string;
    items expire via DynamoDB TTL on expires_at (sessions only, never leads)."""

    def __init__(self, table):
        self._table = table

    def _expiry(self):
        return int(time.time()) + SESSION_TTL_SECONDS

    def create(self):
        sid = str(uuid.uuid4())
        self._table.put_item(
            Item={"session_id": sid, "messages": "[]", "expires_at": self._expiry()},
            ConditionExpression="attribute_not_exists(session_id)",
        )
        return sid

    def get(self, sid):
        item = self._table.get_item(Key={"session_id": sid}).get("Item")
        return None if item is None else json.loads(item["messages"])

    def save(self, sid, messages):
        self._table.put_item(
            Item={"session_id": sid, "messages": json.dumps(messages), "expires_at": self._expiry()}
        )