"""Fixed-window rate limiting. Memory limiter for dev and tests; a DynamoDB limiter
(atomic counter + TTL) with the same allow() method will back the Lambda deploy."""
import time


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