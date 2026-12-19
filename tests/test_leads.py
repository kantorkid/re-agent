import json, boto3, pytest
from src import leads, tools
from botocore.exceptions import ClientError

def test_capture_lead_writes_one_line_for_valid_lead():
    tools.capture_lead("Jake", email="jake@test.com")
    lines = leads.LEADS_FILE.read_text().splitlines()
    assert len(lines) == 1
    saved = json.loads(lines[0])
    assert saved["name"] == "Jake"

def test_capture_lead_writes_nothing_for_invalid_lead():
    tools.capture_lead("Jake", email="jaketest.com")
    assert not leads.LEADS_FILE.exists()

class FakeLeadStore:
    def __init__(self):
        self.seen = []
    def put(self, lead):
        self.seen.append(lead)

def test_save_lead_goes_through_store(monkeypatch):
    store = FakeLeadStore()
    monkeypatch.setattr(leads, "STORE", store)
    leads.save_lead("Test Buyer", email="test@example.com")
    assert len(store.seen) == 1
    assert store.seen[0]["email"] == "test@example.com"
    assert "captured_at" in store.seen[0] and "lead_id" in store.seen[0]

def test_lead_ids_are_unique(monkeypatch):
    store = FakeLeadStore()
    monkeypatch.setattr(leads, "STORE", store)
    leads.save_lead("Buyer One", email="one@example.com")
    leads.save_lead("Buyer Two", email="two@example.com")
    assert store.seen[0]["lead_id"] != store.seen[1]["lead_id"]

@pytest.fixture
def leads_table(fake_aws):
    db = boto3.resource("dynamodb", region_name="us-east-1")
    return db.create_table(
        TableName="re-agent-leads",
        KeySchema=[{"AttributeName": "lead_id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "lead_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )


@pytest.mark.parametrize("store_class", ["FileLeadStore", "DynamoLeadStore"])
def test_lead_store_is_write_only(store_class):
    cls = getattr(leads, store_class)
    public = [m for m in dir(cls) if not m.startswith("_")]
    assert public == ["put"]


def sample_lead(lead_id="lead-1"):
    return {"lead_id": lead_id, "name": "Test Buyer", "email": "test@example.com",
            "phone": None, "note": None, "captured_at": "2026-12-19T00:00:00+00:00"}


def test_dynamo_lead_is_stored(leads_table):
    leads.DynamoLeadStore(leads_table).put(sample_lead())
    item = leads_table.get_item(Key={"lead_id": "lead-1"})["Item"]   # read via the table, never the store
    assert item["email"] == "test@example.com"


def test_dynamo_lead_is_never_overwritten(leads_table):
    store = leads.DynamoLeadStore(leads_table)
    store.put(sample_lead())
    with pytest.raises(ClientError):
        store.put({**sample_lead(), "email": "attacker@example.com"})
    assert leads_table.get_item(Key={"lead_id": "lead-1"})["Item"]["email"] == "test@example.com"