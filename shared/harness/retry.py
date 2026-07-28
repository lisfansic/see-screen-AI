from __future__ import annotations

import asyncio
import random
import time
from collections.abc import Callable
from typing import Any

from .types import LLMResponse


def exponential_backoff(attempt: int, base: float = 1.0, max_delay: float = 30.0) -> float:
    delay = min(base * (2 ** attempt) + random.uniform(0, 0.5 * base), max_delay)
    return delay


class CircuitBreaker:
    def __init__(self, threshold: int = 5, recovery_seconds: float = 30.0):
        self.threshold = threshold
        self.recovery_seconds = recovery_seconds
        self.failure_count = 0
        self.last_failure_time = 0.0
        self.open = False

    def call(self, fn: Callable[..., LLMResponse], *args: Any, **kwargs: Any) -> LLMResponse:
        if self.open:
            if time.time() - self.last_failure_time > self.recovery_seconds:
                self.open = False
                self.failure_count = 0
            else:
                return LLMResponse(content="", success=False, error_msg="circuit breaker open")
        resp = fn(*args, **kwargs)
        if not resp.success:
            self.failure_count += 1
            self.last_failure_time = time.time()
            if self.failure_count >= self.threshold:
                self.open = True
        else:
            self.failure_count = 0
        return resp


def with_retry(backend_fn: Callable, max_retries: int = 3) -> Callable:
    def wrapper(*args: Any, **kwargs: Any) -> LLMResponse:
        last_error = ""
        for attempt in range(max_retries + 1):
            resp = backend_fn(*args, **kwargs)
            if resp.success:
                return resp
            last_error = resp.error_msg
            if attempt < max_retries:
                delay = exponential_backoff(attempt)
                time.sleep(delay)
        return LLMResponse(content="", success=False, error_msg=f"all retries failed: {last_error}")
    return wrapper
