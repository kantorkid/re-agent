from src.ratelimit import MemoryRateLimiter

class Clock:
    def __init__(self):
        self.t = 1000.0
    def __call__(self):
        return self.t

def test_allows_up_to_limit_then_blocks():
    rl = MemoryRateLimiter(clock=Clock())
    assert [rl.allow("a", 3, 60) for _ in range(4)] == [True, True, True, False]

def test_keys_are_independent():
    rl = MemoryRateLimiter(clock=Clock())
    assert rl.allow("a", 1, 60)
    assert rl.allow("b", 1, 60)
    assert not rl.allow("a", 1, 60)

def test_window_resets():
    clock = Clock()
    rl = MemoryRateLimiter(clock=clock)
    assert rl.allow("a", 1, 60)
    assert not rl.allow("a", 1, 60)
    clock.t += 60
    assert rl.allow("a", 1, 60)