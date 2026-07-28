from __future__ import annotations

import json
import os
import time
from typing import Any

import httpx

from ..types import LLMRequest, LLMResponse, BackendType


class OpenAIBackend:
    def __init__(self, api_key: str = "", base_url: str = ""):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL", "")).rstrip("/")
        if not self.base_url:
            self.base_url = "https://api.openai.com/v1"

    def execute(self, req: LLMRequest) -> LLMResponse:
        start = time.time()
        model = req.model or "gpt-4o"
        messages = [{"role": "system", "content": req.system_prompt}]
        user_content: list[dict[str, Any]] = []
        if req.images:
            for img_path in req.images:
                with open(img_path, "rb") as f:
                    import base64
                    b64 = base64.b64encode(f.read()).decode("utf-8")
                user_content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{b64}"},
                })
        user_content.append({"type": "text", "text": req.user_prompt})
        messages.append({"role": "user", "content": user_content})

        body: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": req.max_tokens,
            "temperature": req.temperature,
        }

        try:
            resp = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=body,
                timeout=15,
            )
            if resp.status_code == 429:
                retry_after = resp.headers.get("retry-after")
                wait = int(retry_after) if retry_after else 30
                time.sleep(min(wait, 60))
                return LLMResponse(
                    content="",
                    success=False,
                    error_msg=f"429 Too Many Requests (rate limited, waited {wait}s)",
                    duration_ms=(time.time() - start) * 1000,
                )
            resp.raise_for_status()
            data = resp.json()
            choice = data["choices"][0]
            content = choice["message"]["content"]
            usage = data.get("usage", {})
            parsed = json.loads(content) if req.response_schema else None
            cost = self._estimate_cost(model, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
            return LLMResponse(
                content=content,
                parsed=parsed,
                model=data["model"],
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
                cost_usd=cost,
                duration_ms=(time.time() - start) * 1000,
            )
        except Exception as e:
            return LLMResponse(
                content="",
                success=False,
                error_msg=str(e),
                duration_ms=(time.time() - start) * 1000,
            )

    def execute_stream(self, req: LLMRequest):
        model = req.model or "gpt-4o"
        messages = [{"role": "system", "content": req.system_prompt}]
        user_content: list[dict[str, Any]] = [{"type": "text", "text": req.user_prompt}]
        messages.append({"role": "user", "content": user_content})

        body: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": req.max_tokens,
            "temperature": req.temperature,
            "stream": True,
        }

        with httpx.stream(
            "POST",
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            json=body,
            timeout=60,
        ) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if line.startswith("data: ") and not line.startswith("data: [DONE]"):
                    try:
                        chunk = json.loads(line[6:])
                        delta = chunk["choices"][0].get("delta", {}).get("content", "")
                        if delta:
                            yield delta
                    except (json.JSONDecodeError, KeyError, IndexError):
                        continue

    def _estimate_cost(self, model: str, prompt: int, completion: int) -> float:
        rates = {
            "gpt-4o": (2.50, 10.00),
            "gpt-4o-mini": (0.15, 0.60),
        }
        rate = rates.get(model, rates["gpt-4o"])
        return (prompt * rate[0] + completion * rate[1]) / 1_000_000
