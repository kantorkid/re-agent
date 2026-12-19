"""Fixed-window rate limiting. Memory limiter for dev and tests; DynamoDB limiter
(one atomic conditional update + TTL) with the same allow() for the Lambda deploy."""
import time

from botocore.exceptions import ClientError


class MemoryRateLimiter:
    def __init__(self, clock=time.time):
        self._clock = clock
        self._counts = {}

    def allow(self, key, limit, window_seconds):
        window = int(self._clock() // window_seconds)
        slot = (key, window_seconds, window)
        count = self._counts.get(slot, 0)
        if count >= limit:
            return False
        self._counts[slot] = count + 1
        return True


class DynamoRateLimiter:
    """Same allow() contract. One atomic conditional UpdateItem per request, so all
    Lambda instances share one counter. Counters expire via TTL on expires_at.
    Any DynamoDB error other than 'over the limit' raises: fail closed, never unlimited."""

    def __init__(self, table, clock=time.time):
        self._table = table
        self._clock = clock

    def allow(self, key, limit, window_seconds):
        window = int(self._clock() // window_seconds)
        try:
            self._table.update_item(
                Key={"pk": f"{key}#{window_seconds}#{window}"},
                UpdateExpression="ADD hits :one SET expires_at = if_not_exists(expires_at, :exp)",
                ConditionExpression="attribute_not_exists(hits) OR hits < :limit",
                ExpressionAttributeValues={
                    ":one": 1,
                    ":limit": limit,
                    ":exp": (window + 1) * window_seconds + 60,
                },
            )
            return True
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                return False
            raise