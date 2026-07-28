from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal


class TaskType(str, Enum):
    VLM_ANALYZE = "vlm_analyze"
    CLASSIFY = "classify"
    SUMMARIZE = "summarize"
    CHAT = "chat"
    TODO_INFER = "todo_infer"


class BackendType(str, Enum):
    OPENAI = "openai"
    LOCAL = "local"


@dataclass
class HarnessConfig:
    default_backend: BackendType = BackendType.OPENAI
    cache_ttl: int = 300
    rate_limit_rpm: int = 10
    circuit_breaker_threshold: int = 5
    max_retries: int = 1
    max_validation_retries: int = 2
    openai_api_key: str = ""
    openai_base_url: str = ""
    local_model_endpoint: str = ""
    local_model_name: str = "qwen-vl"

    def __post_init__(self):
        import os
        if self.openai_api_key == "":
            self.openai_api_key = os.getenv("OPENAI_API_KEY", "")
        if self.openai_base_url == "":
            self.openai_base_url = os.getenv("OPENAI_BASE_URL", "")
        if self.rate_limit_rpm == 10:
            self.rate_limit_rpm = int(os.getenv("HARNESS_RATE_LIMIT_RPM", "10"))
        if self.max_retries == 1:
            self.max_retries = int(os.getenv("HARNESS_MAX_RETRIES", "1"))
        if self.max_validation_retries == 2:
            self.max_validation_retries = int(os.getenv("HARNESS_MAX_VALIDATION_RETRIES", "2"))
        if self.cache_ttl == 300:
            self.cache_ttl = int(os.getenv("HARNESS_CACHE_TTL", "300"))


@dataclass
class LLMRequest:
    task: TaskType
    model: str = ""
    system_prompt: str = ""
    user_prompt: str = ""
    images: list[str] = field(default_factory=list)
    response_schema: type | None = None
    max_tokens: int = 512
    temperature: float = 0.1


@dataclass
class LLMResponse:
    content: str
    parsed: dict[str, Any] | None = None
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0
    cached: bool = False
    success: bool = True
    error_msg: str = ""
    duration_ms: float = 0.0


TASK_ROUTES: dict[TaskType, dict[str, Any]] = {
    TaskType.VLM_ANALYZE: {"priority": ["gpt-4o", "qwen-vl"], "max_tokens": 512},
    TaskType.CLASSIFY: {"priority": ["gpt-4o-mini", "llama3"], "max_tokens": 64},
    TaskType.SUMMARIZE: {"priority": ["gpt-4o-mini", "qwen"], "max_tokens": 1024},
    TaskType.CHAT: {"priority": ["gpt-4o-mini", "qwen"], "max_tokens": 2048},
    TaskType.TODO_INFER: {"priority": ["gpt-4o-mini", "llama3"], "max_tokens": 512},
}
