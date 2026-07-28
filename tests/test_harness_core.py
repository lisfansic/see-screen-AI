from __future__ import annotations

import time
from unittest.mock import patch

from pydantic import BaseModel

from shared.harness.rate_limit import RateLimiter, TokenBucket
from shared.harness.retry import CircuitBreaker, exponential_backoff, with_retry
from shared.harness.structured import build_repair_prompt, extract_json, validate_and_repair, validate_response
from shared.harness.types import LLMResponse


# --- Schemas for tests ---

class SampleSchema(BaseModel):
    name: str
    value: int


class SampleSchemaOptional(BaseModel):
    key: str
    flag: bool = False


# --- extract_json tests ---

def test_extract_json_from_code_block():
    text = 'Some text\n```json\n{"name": "test", "value": 42}\n```\nmore text'
    result = extract_json(text)
    assert result == {"name": "test", "value": 42}


def test_extract_json_from_json_block():
    text = '```\n{"name": "test", "value": 42}\n```'
    result = extract_json(text)
    assert result == {"name": "test", "value": 42}


def test_extract_json_raw():
    text = '{"name": "test", "value": 42}'
    result = extract_json(text)
    assert result == {"name": "test", "value": 42}


def test_extract_json_non_json():
    text = "This is just plain text with no JSON"
    result = extract_json(text)
    assert result is None


def test_extract_json_invalid_json_in_block():
    text = '```json\n{"name": broken\n```'
    result = extract_json(text)
    assert result is None


# --- validate_response tests ---

def test_validate_response_valid():
    text = '{"name": "alice", "value": 10}'
    result, error = validate_response(text, SampleSchema)
    assert error is None
    assert result is not None
    assert result.name == "alice"
    assert result.value == 10


def test_validate_response_invalid():
    text = '{"name": "alice", "value": "not_a_number"}'
    result, error = validate_response(text, SampleSchema)
    assert result is None
    assert error is not None
    assert "value" in error


def test_validate_response_no_json():
    text = "no json here"
    result, error = validate_response(text, SampleSchema)
    assert result is None
    assert error == "No valid JSON found in response"


def test_validate_response_missing_field():
    text = '{"name": "alice"}'
    result, error = validate_response(text, SampleSchema)
    assert result is None
    assert error is not None
    assert "value" in error


# --- validate_and_repair tests ---

def test_validate_and_repair_valid_first_try():
    text = '{"name": "bob", "value": 3}'
    result, error = validate_and_repair(text, SampleSchema)
    assert error is None
    assert result is not None
    assert result.name == "bob"


def test_validate_and_repair_all_fail():
    text = "completely invalid"
    result, error = validate_and_repair(text, SampleSchema)
    assert result is None
    assert error is not None


def test_build_repair_prompt():
    prompt = build_repair_prompt("field 'name' required", SampleSchema)
    assert "field 'name' required" in prompt
    assert "SampleSchema" in prompt or '"type":"object"' in prompt


# --- exponential_backoff tests ---

def test_exponential_backoff_increases():
    delays = [exponential_backoff(i, base=1.0, max_delay=30.0) for i in range(5)]
    for i in range(1, len(delays)):
        assert delays[i] >= delays[i - 1] * 0.5  # non-decreasing with jitter


def test_exponential_backoff_bounded():
    max_delay = 5.0
    for i in range(10):
        delay = exponential_backoff(i, base=1.0, max_delay=max_delay)
        assert delay <= max_delay + 0.5  # jitter can push slightly over


def test_exponential_backoff_zero_base():
    assert exponential_backoff(0, base=0.0, max_delay=30.0) == 0.0


# --- CircuitBreaker tests ---

def test_circuit_breaker_stays_closed_on_success():
    cb = CircuitBreaker(threshold=3, recovery_seconds=10.0)
    def ok_fn():
        return LLMResponse(content="ok", success=True)
    resp = cb.call(ok_fn)
    assert resp.success
    assert not cb.open


def test_circuit_breaker_opens_after_threshold():
    cb = CircuitBreaker(threshold=3, recovery_seconds=60.0)
    def fail_fn():
        return LLMResponse(content="", success=False, error_msg="fail")
    for _ in range(3):
        cb.call(fail_fn)
    assert cb.open


def test_circuit_breaker_returns_error_when_open():
    cb = CircuitBreaker(threshold=2, recovery_seconds=60.0)
    def fail_fn():
        return LLMResponse(content="", success=False, error_msg="fail")
    cb.call(fail_fn)
    cb.call(fail_fn)  # opens breaker
    resp = cb.call(fail_fn)
    assert not resp.success
    assert resp.error_msg == "circuit breaker open"


def test_circuit_breaker_recovers_after_timeout():
    cb = CircuitBreaker(threshold=2, recovery_seconds=0.01)
    def fail_fn():
        return LLMResponse(content="", success=False, error_msg="fail")
    cb.call(fail_fn)
    cb.call(fail_fn)
    assert cb.open
    time.sleep(0.02)
    resp = cb.call(fail_fn)
    assert not cb.open


def test_circuit_breaker_resets_on_success():
    cb = CircuitBreaker(threshold=2, recovery_seconds=60.0)
    def fail_fn():
        return LLMResponse(content="", success=False, error_msg="fail")
    def ok_fn():
        return LLMResponse(content="ok", success=True)
    cb.call(fail_fn)
    cb.call(ok_fn)
    assert cb.failure_count == 0
    assert not cb.open


# --- with_retry tests ---

def test_with_retry_succeeds_first_try():
    call_count = 0
    def fn(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return LLMResponse(content="ok", success=True)
    wrapped = with_retry(fn, max_retries=3)
    resp = wrapped()
    assert resp.success
    assert resp.content == "ok"
    assert call_count == 1


def test_with_retry_succeeds_on_retry():
    call_count = 0
    def fn(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            return LLMResponse(content="", success=False, error_msg="not yet")
        return LLMResponse(content="ok", success=True)
    wrapped = with_retry(fn, max_retries=4)
    resp = wrapped()
    assert resp.success
    assert resp.content == "ok"
    assert call_count == 3


def test_with_retry_all_fail():
    call_count = 0
    def fn(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return LLMResponse(content="", success=False, error_msg="always fail")
    wrapped = with_retry(fn, max_retries=2)
    resp = wrapped()
    assert not resp.success
    assert "all retries failed" in resp.error_msg
    assert call_count == 3  # initial + 2 retries


# --- TokenBucket tests ---

def test_token_bucket_initial_capacity():
    bucket = TokenBucket(rate=10.0, capacity=5)
    assert bucket.tokens == 5.0


def test_token_bucket_consume_success():
    bucket = TokenBucket(rate=10.0, capacity=5)
    assert bucket.consume(3)
    assert bucket.tokens == 2.0


def test_token_bucket_exhaustion():
    bucket = TokenBucket(rate=10.0, capacity=5)
    assert bucket.consume(5)
    assert not bucket.consume(1)


def test_token_bucket_refill_with_time():
    bucket = TokenBucket(rate=10.0, capacity=10)
    bucket.tokens = 0.0
    bucket.last_refill = time.time() - 1.0  # 1 second elapsed
    assert bucket.consume(5)
    assert bucket.tokens <= 5.0


def test_token_bucket_cannot_exceed_capacity():
    bucket = TokenBucket(rate=100.0, capacity=10)
    bucket.tokens = 5.0
    bucket.last_refill = time.time() - 1.0
    bucket.consume(1)
    assert bucket.tokens <= 10.0


# --- RateLimiter tests ---

def test_rate_limiter_get_bucket():
    limiter = RateLimiter()
    bucket = limiter.get_bucket("gpt-4", rpm=60)
    assert bucket.capacity == 60
    assert bucket.rate == 1.0  # 60/60


def test_rate_limiter_separate_buckets():
    limiter = RateLimiter()
    bucket_a = limiter.get_bucket("model-a", rpm=60)
    bucket_b = limiter.get_bucket("model-b", rpm=120)
    assert bucket_a is not bucket_b
    assert bucket_b.capacity == 120
    assert bucket_b.rate == 2.0


def test_rate_limiter_returns_same_bucket():
    limiter = RateLimiter()
    b1 = limiter.get_bucket("same-model")
    b2 = limiter.get_bucket("same-model")
    assert b1 is b2


def test_rate_limiter_wait_if_needed():
    limiter = RateLimiter()
    bucket = limiter.get_bucket("fast-model", rpm=3600)
    bucket.tokens = 0.0
    t0 = time.time()
    limiter.wait_if_needed("fast-model", rpm=3600)
    elapsed = time.time() - t0
    assert elapsed < 0.1  # refills fast
