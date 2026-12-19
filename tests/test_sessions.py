import boto3
import pytest
from moto import mock_aws
from src.sessions import MemorySessionStore, DynamoSessionStore


@pytest.fixture
def dynamo_table(monkeypatch):
    # Fake credentials so a test can never touch the real account.
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    with mock_aws():
        db = boto3.resource("dynamodb", region_name="us-east-1")
        table = db.create_table(
            TableName="re-agent-sessions",
            KeySchema=[{"AttributeName": "session_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "session_id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        yield table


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