from __future__ import annotations

import json
import os
import time

import httpx

from ..types import LLMRequest, LLMResponse


class LocalBackend:
    def __init__(self, endpoint: str = "", model: str = ""):
        self.endpoint = (endpoint or os.getenv("LOCAL_VLM_ENDPOINT", "http://localhost:11434")).rstrip("/")
        self.model = model or os.getenv("LOCAL_VLM_MODEL", "qwen-vl")

    def execute(self, req: LLMRequest) -> LLMResponse:
        start = time.time()
        model = req.model or self.model
        messages = [{"role": "system", "content": req.system_prompt}]
        user_content = [{"type": "text", "text": req.user_prompt}]
        if req.images:
            for img_path in req.images:
                with open(img_path, "rb") as f:
                    import base64
                    b64 = base64.b64encode(f.read()).decode("utf-8")
                user_content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})
        messages.append({"role": "user", "content": user_content})

        body = {"model": model, "messages": messages, "stream": False}
        try:
            resp = httpx.post(f"{self.endpoint}/v1/chat/completions", json=body, timeout=120)
            resp.raise_for_status()
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content) if req.response_schema else None
            usage = data.get("usage", {})
            return LLMResponse(
                content=content,
                parsed=parsed,
                model=model,
                prompt_tokens=usage.get("prompt_tokens", 0),
                completion_tokens=usage.get("completion_tokens", 0),
                duration_ms=(time.time() - start) * 1000,
            )
        except Exception as e:
            return LLMResponse(
                content="", success=False, error_msg=str(e),
                duration_ms=(time.time() - start) * 1000,
            )
