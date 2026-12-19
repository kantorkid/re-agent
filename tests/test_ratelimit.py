import boto3
import pytest
from src.ratelimit import MemoryRateLimiter, DynamoRateLimiter


class Clock:
    def __init__(self):
        self.t = 1000.0
    def __call__(self):
        return self.t


@pytest.fixture
def dynamo_table(fake_aws):
    db = boto3.resource("dynamodb", region_name="us-east-1")
    return db.create_table(
        TableName="re-agent-ratelimits",
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )


@pytest.fixture(params=["memory", "dynamo"])
def make_limiter(request):
    if request.param == "memory":
        return lambda clock: MemoryRateLimiter(clock=clock)
    table = request.getfixturevalue("dynamo_table")
    return lambda clock: DynamoRateLimiter(table, clock=clock)


# Contract: both limiters must pass these.
def test_allows_up_to_limit_then_blocks(make_limiter):
    rl = make_limiter(Clock())
    assert [rl.allow("a", 3, 60) for _ in range(4)] == [True, True, True, False]

def test_keys_are_independent(make_limiter):
    rl = make_limiter(Clock())
    assert rl.allow("a", 1, 60)
    assert rl.allow("b", 1, 60)
    assert not rl.allow("a", 1, 60)

def test_window_resets(make_limiter):
    clock = Clock()
    rl = make_limiter(clock)
    assert rl.allow("a", 1, 60)
    assert not rl.allow("a", 1, 60)
    clock.t += 60
    assert rl.allow("a", 1, 60)


# DynamoDB-specific
def test_limit_is_shared_across_instances(dynamo_table):
    clock = Clock()
    one = DynamoRateLimiter(dynamo_table, clock=clock)
    two = DynamoRateLimiter(dynamo_table, clock=clock)
    assert one.allow("a", 2, 60)
    assert two.allow("a", 2, 60)
    assert not one.allow("a", 2, 60)   # a second Lambda instance can't reset the count

def test_dynamo_counters_expire(dynamo_table):
    DynamoRateLimiter(dynamo_table, clock=Clock()).allow("a", 5, 60)
    item = dynamo_table.scan()["Items"][0]
    assert int(item["expires_at"]) > 1000