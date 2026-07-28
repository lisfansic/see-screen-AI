from __future__ import annotations

import hashlib
import os
import time
from typing import Any

from pydantic import BaseModel, ValidationError

from .backends import OpenAIBackend, LocalBackend
from .cache import SemanticCache
from .cost import CostTracker
from .prompt import get_prompt
from .rate_limit import RateLimiter
from .retry import CircuitBreaker, with_retry
from .structured import build_repair_prompt, validate_and_repair, validate_response
from .types import BackendType, HarnessConfig, LLMRequest, LLMResponse, TaskType, TASK_ROUTES


class LLMHarness:
    def __init__(self, config: HarnessConfig | None = None):
        self.config = config or HarnessConfig()
        self.openai = OpenAIBackend(api_key=self.config.openai_api_key, base_url=self.config.openai_base_url)
        self.local = LocalBackend(endpoint=self.config.local_model_endpoint, model=self.config.local_model_name)
        self.cache = SemanticCache(ttl=self.config.cache_ttl)
        self.cost = CostTracker()
        self.rate_limiter = RateLimiter()
        self.circuit_breaker = CircuitBreaker(threshold=self.config.circuit_breaker_threshold)
        self._backends = {BackendType.OPENAI: self.openai, BackendType.LOCAL: self.local}

    def _image_signature(self, images: list[str]) -> str:
        # Content-addressable cache based on first 4096 bytes of each image.
        # TODO: replace with MobileCLIP-S0 semantic embedding for true semantic caching.
        parts = []
        for img in sorted(images):
            parts.append(img)
            try:
                with open(img, "rb") as f:
                    data = f.read(4096)
                parts.append(hashlib.sha256(data).hexdigest())
            except OSError:
                pass
        return hashlib.sha256("|".join(parts).encode()).hexdigest()

    def _signature_to_embedding(self, signature: str) -> list[float]:
        digest = hashlib.sha256(signature.encode()).digest()
        return [float(b) / 255.0 for b in digest[:8]]

    def analyze(
        self,
        task: TaskType | str,
        images: list[str] | None = None,
        response_schema: type[BaseModel] | None = None,
        system_prompt: str = "",
        user_prompt: str = "",
        max_retries: int | None = None,
        cache_ttl: int | None = None,
        temperature: float = 0.1,
        event_ref: str = "",
        model: str | None = None,
        max_validation_retries: int | None = None,
    ) -> BaseModel | str:
        """Structured output with Pydantic schema validation and repair-retry.
        Returns a BaseModel when response_schema is set, else raw content."""
        task_enum = TaskType(task) if isinstance(task, str) else task
        route = TASK_ROUTES.get(task_enum, {"priority": ["gpt-4o"], "max_tokens": 512})
        backend_model = model or route["priority"][0]
        max_tokens = route["max_tokens"]
        retries = max_retries if max_retries is not None else self.config.max_retries
        valid_retries = max_validation_retries if max_validation_retries is not None else self.config.max_validation_retries

        import json as _json
        if response_schema:
            _schema = _json.dumps(response_schema.model_json_schema(), ensure_ascii=False)
            system_prompt = (
                system_prompt
                + f"\n\n请严格按照以下JSON格式返回，不要包含markdown代码块:\n{_schema}"
            )

        req = LLMRequest(
            task=task_enum,
            model=backend_model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            images=images or [],
            response_schema=response_schema,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        if task_enum == TaskType.VLM_ANALYZE and images:
            sig = self._image_signature(images)
            emb = self._signature_to_embedding(sig)
            sys_prompt_hash = hashlib.md5(system_prompt.encode()).hexdigest()[:16]
            if cache_ttl is not None:
                self.cache.ttl = cache_ttl
            cached = self.cache.get(
                task=task_enum.value,
                embedding=emb,
                threshold=1.0,
                system_prompt_hash=sys_prompt_hash,
            )
            if cache_ttl is not None:
                self.cache.ttl = self.config.cache_ttl
            if cached is not None:
                if response_schema:
                    validated, _ = validate_and_repair(cached, response_schema)
                    if validated:
                        return validated
                return cached

        if task_enum == TaskType.VLM_ANALYZE:
            self.rate_limiter.wait_if_needed("_global", self.config.rate_limit_rpm)

        last_error: str = ""
        for valid_attempt in range(valid_retries + 1):
            if valid_attempt > 0:
                assert response_schema is not None, "Cannot retry validation without response_schema"
                repair_prompt = build_repair_prompt(last_error, response_schema)
                req = LLMRequest(
                    task=task_enum,
                    model=backend_model,
                    system_prompt=system_prompt,
                    user_prompt=repair_prompt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )

            backend_fn = with_retry(
                lambda r: self._pick_backend().execute(r), max_retries=retries
            )
            resp = self.circuit_breaker.call(backend_fn, req)

            self.cost.log(
                task=task_enum.value, model=resp.model,
                prompt_tokens=resp.prompt_tokens, completion_tokens=resp.completion_tokens,
                cost_usd=resp.cost_usd, cached=resp.cached, success=resp.success,
                error_msg=resp.error_msg, event_ref=event_ref,
            )

            if not resp.success:
                raise RuntimeError(f"LLM call failed: {resp.error_msg}")

            if response_schema:
                validated = None
                if resp.parsed:
                    try:
                        validated = response_schema.model_validate(resp.parsed)
                    except ValidationError as e:
                        last_error = str(e)
                if validated is None:
                    validated, ve_error = validate_response(resp.content, response_schema)
                    if ve_error is not None:
                        last_error = ve_error
                if validated is not None:
                    if task_enum == TaskType.VLM_ANALYZE and images and resp.success:
                        self._cache_response(task_enum, images, system_prompt, resp, cache_ttl)
                    return validated
                if valid_attempt < valid_retries:
                    continue
                raise RuntimeError(
                    f"Failed to validate LLM response against schema "
                    f"after {valid_retries + 1} attempts. Last error: {last_error}"
                )

            if task_enum == TaskType.VLM_ANALYZE and images and resp.success:
                self._cache_response(task_enum, images, system_prompt, resp, cache_ttl)

            return resp.content

        raise RuntimeError("Unreachable: analyze loop must return or raise")

    def analyze_stream(
        self,
        task: TaskType | str,
        user_prompt: str = "",
        system_prompt: str = "",
        temperature: float = 0.1,
    ):
        """Raw text streaming for chat-style UX. No schema, no validation.
        Used when streaming tokens to the user."""
        task_enum = TaskType(task) if isinstance(task, str) else task
        route = TASK_ROUTES.get(task_enum, {"priority": ["gpt-4o"], "max_tokens": 512})
        model = route["priority"][0]
        max_tokens = route["max_tokens"]

        req = LLMRequest(
            task=task_enum,
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        yield from self._pick_backend().execute_stream(req)

    def _cache_response(
        self,
        task_enum: TaskType,
        images: list[str],
        system_prompt: str,
        resp: LLMResponse,
        cache_ttl: int | None,
    ) -> None:
        sig = self._image_signature(images)
        emb = self._signature_to_embedding(sig)
        sys_prompt_hash = hashlib.md5(system_prompt.encode()).hexdigest()[:16]
        if cache_ttl is not None:
            self.cache.ttl = cache_ttl
        self.cache.set(
            task=task_enum.value,
            embedding=emb,
            response=resp.content,
            model=resp.model,
            system_prompt_hash=sys_prompt_hash,
        )
        if cache_ttl is not None:
            self.cache.ttl = self.config.cache_ttl

    def _pick_backend(self):
        # TODO: use route priority to select backend based on model availability
        backend_type = self.config.default_backend
        return self._backends[backend_type]


_llm_harness: LLMHarness | None = None


def get_llm_harness() -> LLMHarness:
    global _llm_harness
    if _llm_harness is None:
        _llm_harness = LLMHarness()
    return _llm_harness

