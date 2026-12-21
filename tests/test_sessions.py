import boto3
import pytest
from src.sessions import MemorySessionStore, DynamoSessionStore


@pytest.fixture
def dynamo_table(fake_aws):
    db = boto3.resource("dynamodb", region_name="us-east-1")
    return db.create_table(
        TableName="re-agent-sessions",
        KeySchema=[{"AttributeName": "session_id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "session_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )


@pytest.fixture(params=["memory", "dynamo"])
def store(request):
    if request.param == "memory":
        return MemorySessionStore()
    return DynamoSessionStore(request.getfixturevalue("dynamo_table"))


# Contract: both stores must pass these.
def test_new_session_starts_empty(store):
    assert store.get(store.create()) == []

def test_unknown_session_is_none(store):
    assert store.get("made-up") is None

def test_saved_history_round_trips(store):
    sid = store.create()
    store.save(sid, [{"role": "user", "content": "hi"}])
    assert store.get(sid) == [{"role": "user", "content": "hi"}]

def test_changes_without_save_are_lost(store):
    sid = store.create()
    store.get(sid).append({"role": "user", "content": "unsaved"})
    assert store.get(sid) == []

def test_session_ids_are_unique_and_long(store):
    a, b = store.create(), store.create()
    assert a != b and len(a) >= 32


# DynamoDB-specific
def test_dynamo_sessions_expire(dynamo_table):
    store = DynamoSessionStore(dynamo_table)
    sid = store.create()
    item = dynamo_table.get_item(Key={"session_id": sid})["Item"]
    assert int(item["expires_at"]) > 0

def test_dynamo_rejects_non_json_history(dynamo_table):
    store = DynamoSessionStore(dynamo_table)
    sid = store.create()
    with pytest.raises(TypeError):
        store.save(sid, [{"role": "assistant", "content": object()}])

# --- SDK content blocks in history (live 500 on Dec 21, 2026) -----------------
from anthropic.types import TextBlock, ToolUseBlock


def sdk_history():
    """What the agent really stores after a tool call: SDK objects, not dicts."""
    return [
        {"role": "user", "content": "Norfolk, 4 bedrooms"},
        {"role": "assistant", "content": [
            TextBlock(text="Let me search.", type="text"),
            ToolUseBlock(id="toolu_01", name="search_listings",
                         input={"city": "Norfolk", "beds": 4, "baths": 2.5}, type="tool_use"),
        ]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_01", "content": "[]"}]},
    ]


def test_sdk_blocks_round_trip_as_plain_dicts(store):
    # The Dynamo store's json.dumps raised on ToolUseBlock -> HTTP 500 on any tool-using reply.
    # The memory store hid it by keeping Python objects. Both must now return the same plain dicts.
    sid = store.create()
    store.save(sid, sdk_history())
    assert store.get(sid)[1]["content"] == [
        {"type": "text", "text": "Let me search."},
        {"type": "tool_use", "id": "toolu_01", "name": "search_listings",
         "input": {"city": "Norfolk", "beds": 4, "baths": 2.5}},
    ]


def test_unknown_objects_still_rejected(store):
    # Only SDK models are converted. Anything else fails loudly in every store.
    sid = store.create()
    with pytest.raises(TypeError):
        store.save(sid, [{"role": "user", "content": object()}])
