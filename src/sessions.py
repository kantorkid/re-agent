"""Conversation history storage. Memory store for dev and tests; a DynamoDB store
with the same three methods backs the Lambda deploy. Both keep history as plain
JSON, so dev and tests behave exactly like production."""
import json
import time
import uuid

SESSION_TTL_SECONDS = 24 * 3600


def _jsonable(o):
    """json default: SDK content blocks (pydantic models) -> the plain dicts the API accepts back.
    Anything else is still an error, so unexpected objects are never stored silently."""
    dump = getattr(o, "model_dump", None)
    if callable(dump):
        return dump(mode="json", exclude_none=True)
    raise TypeError(f"Object of type {type(o).__name__} is not JSON serializable")


def to_json(messages):
    return json.dumps(messages, default=_jsonable)


class MemorySessionStore:
    def __init__(self):
        self._data = {}

    def create(self):
        sid = str(uuid.uuid4())
        self._data[sid] = "[]"
        return sid

    def get(self, sid):
        raw = self._data.get(sid)
        return None if raw is None else json.loads(raw)

    def save(self, sid, messages):
        self._data[sid] = to_json(messages)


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
            Item={"session_id": sid, "messages": to_json(messages), "expires_at": self._expiry()}
        )
