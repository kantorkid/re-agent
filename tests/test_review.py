import pytest, boto3
from src.review import open_review, is_pending, resolve, REVIEW, config_for
from src import audit, review
from tests.test_agent import logged_events
from langgraph.checkpoint.memory import InMemorySaver


def test_human_reply_with_referral_is_blocked():
    rid = open_review("gate_block")
    assert resolve(rid, {"action": "reply", "text": "Check Zillow for comps."}) is None
    records = audit._read_records()
    assert records[-1]["details"] == {"rule": "off_platform_referral"}
    assert "Zillow" not in str(records)


def test_human_reply_with_email_is_blocked():
    rid = open_review("gate_block")
    assert resolve(rid, {"action": "reply", "text": "Email me at agent@example.com"}) is None
    assert "human_reply_blocked" in logged_events()


def test_reply_logged_by_decision_only():
    rid = open_review("gate_block")
    resolve(rid, {"action": "reply", "text": "An agent will call you today."})
    records = audit._read_records()
    assert records[-1]["details"] == {"decision": "reply"}
    assert "call you today" not in str(records)


def test_dismiss_logged():
    rid = open_review("gate_block")
    resolve(rid, {"action": "dismiss"})
    assert audit._read_records()[-1]["details"] == {"decision": "dismiss"}


def test_invalid_decision_logged():
    rid = open_review("gate_block")
    resolve(rid, {"action": "send_everything"})
    assert audit._read_records()[-1]["details"] == {"decision": "invalid"}

def test_review_pauses_until_human_decides():
    rid = open_review("prescreen_fair_housing")
    assert is_pending(rid)


def test_human_reply_is_returned_and_closes_review():
    rid = open_review("gate_block")
    assert resolve(rid, {"action": "reply", "text": "An agent will call you today."}) == "An agent will call you today."
    assert not is_pending(rid)


def test_dismiss_sends_nothing():
    rid = open_review("gate_block")
    assert resolve(rid, {"action": "dismiss"}) is None


def test_unknown_action_fails_closed():
    rid = open_review("gate_block")
    assert resolve(rid, {"action": "send_everything"}) is None


def test_cannot_resolve_twice():
    rid = open_review("gate_block")
    resolve(rid, {"action": "dismiss"})
    with pytest.raises(ValueError):
        resolve(rid, {"action": "reply", "text": "late reply"})


def test_unknown_review_id_rejected():
    with pytest.raises(ValueError):
        resolve("not-a-real-id", {"action": "dismiss"})


def test_review_state_holds_no_conversation():
    rid = open_review("prescreen_fair_housing")
    assert set(REVIEW.get_state(config_for(rid)).values) == {"reason", "reply"}

def test_review_survives_restart_with_shared_storage(monkeypatch):
    saver = InMemorySaver()
    monkeypatch.setattr(review, "REVIEW", review.build_review(saver))
    rid = review.open_review("prescreen_fair housing")
    monkeypatch.setattr(review, "REVIEW", review.build_review(saver))  # new Lambda instance, same storage
    assert review.is_pending(rid)
    assert review.resolve(rid, {"action": "dismiss"}) is None
    assert not review.is_pending(rid)

def test_review_lost_without_shared_storage(monkeypatch):
    # Documents why Lambda needs a shared checkpointer.
    monkeypatch.setattr(review, "REVIEW", review.build_review(InMemorySaver()))
    rid = review.open_review("prescreen_fair housing")
    monkeypatch.setattr(review, "REVIEW", review.build_review(InMemorySaver()))
    assert not review.is_pending(rid)

@pytest.fixture
def review_table(fake_aws):
    db = boto3.resource("dynamodb", region_name="us-east-1")
    db.create_table(
        TableName="re-agent-reviews",
        KeySchema=[
            {"AttributeName": "PK", "KeyType": "HASH"},
            {"AttributeName": "SK", "KeyType": "RANGE"},
        ],
        AttributeDefinitions=[
            {"AttributeName": "PK", "AttributeType": "S"},
            {"AttributeName": "SK", "AttributeType": "S"},
        ],
        BillingMode="PAY_PER_REQUEST",
    )
    return "re-agent-reviews"


def test_review_survives_restart_on_dynamodb(monkeypatch, review_table):
    monkeypatch.setattr(review, "REVIEW", review.build_review(review.dynamo_checkpointer(review_table)))
    rid = review.open_review("prescreen_fair housing")
    # A second Lambda instance: new graph, new checkpointer, same table.
    monkeypatch.setattr(review, "REVIEW", review.build_review(review.dynamo_checkpointer(review_table)))
    assert review.is_pending(rid)
    assert review.resolve(rid, {"action": "dismiss"}) is None
    assert not review.is_pending(rid)


def test_resolved_review_cannot_be_replayed_on_another_instance(monkeypatch, review_table):
    monkeypatch.setattr(review, "REVIEW", review.build_review(review.dynamo_checkpointer(review_table)))
    rid = review.open_review("prescreen_fair housing")
    review.resolve(rid, {"action": "dismiss"})
    monkeypatch.setattr(review, "REVIEW", review.build_review(review.dynamo_checkpointer(review_table)))
    with pytest.raises(ValueError):
        review.resolve(rid, {"action": "reply", "text": "An agent will call you."})

def test_resolved_review_cannot_be_replayed_on_another_instance(monkeypatch, review_table):
    monkeypatch.setattr(review, "REVIEW", review.build_review(review.dynamo_checkpointer(review_table)))
    rid = review.open_review("prescreen_fair housing")
    review.resolve(rid, {"action": "dismiss"})
    monkeypatch.setattr(review, "REVIEW", review.build_review(review.dynamo_checkpointer(review_table)))
    assert review.REVIEW.get_state(review.config_for(rid)).values.get("reason") == "prescreen_fair housing"   # B sees it
    with pytest.raises(ValueError):
        review.resolve(rid, {"action": "reply", "text": "An agent will call you."})