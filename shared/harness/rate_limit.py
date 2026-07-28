from __future__ import annotations

import threading
import time
from collections import defaultdict


class TokenBucket:
    def __init__(self, rate: float, capacity: int):
        self.rate = rate
        self.capacity = capacity
        self.tokens = float(capacity)
        self.last_refill = time.time()
        self._event = threading.Event()

    def consume(self, tokens: int = 1) -> bool:
        now = time.time()
        elapsed = now - self.last_refill
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last_refill = now
        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False

    def time_until_available(self, tokens: int = 1) -> float:
        if self.tokens >= tokens:
            return 0.0
        return max(0.0, (tokens - self.tokens) / self.rate)


class RateLimiter:
    def __init__(self):
        self._buckets: dict[str, TokenBucket] = {}

    def get_bucket(self, model: str, rpm: int = 60) -> TokenBucket:
        if model not in self._buckets:
            self._buckets[model] = TokenBucket(rate=rpm / 60, capacity=rpm)
        return self._buckets[model]

    def wait_if_needed(self, model: str, rpm: int = 60) -> None:
        bucket = self.get_bucket(model, rpm)
        while not bucket.consume():
            wait = bucket.time_until_available()
            if wait > 0:
                time.sleep(min(wait, 1.0))
            else:
                time.sleep(0.1)
