from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel, ValidationError


def extract_json(text: str) -> dict[str, Any] | None:
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def validate_response(text: str, schema: type[BaseModel]) -> tuple[BaseModel | None, str | None]:
    data = extract_json(text)
    if data is None:
        return None, "No valid JSON found in response"
    try:
        return schema.model_validate(data), None
    except ValidationError as e:
        return None, str(e)


def validate_and_repair(
    raw_content: str,
    schema: type[BaseModel],
) -> tuple[BaseModel | None, str | None]:
    return validate_response(raw_content, schema)


def build_repair_prompt(error: str, schema: type[BaseModel]) -> str:
    import json as _json
    schema_str = _json.dumps(schema.model_json_schema(), ensure_ascii=False)
    return (
        f"上一步的回复格式不符合要求。校验错误：{error}\n\n"
        f"请严格按照以下 JSON Schema 返回，不要包含 markdown 代码块或其他文字：\n{schema_str}"
    )
