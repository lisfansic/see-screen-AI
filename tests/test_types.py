from shared.harness.types import TaskType, BackendType, HarnessConfig, LLMRequest, LLMResponse, TASK_ROUTES


def test_tasktype_enum_values():
    assert TaskType.VLM_ANALYZE.value == "vlm_analyze"
    assert TaskType.CLASSIFY.value == "classify"
    assert TaskType.SUMMARIZE.value == "summarize"
    assert TaskType.CHAT.value == "chat"
    assert TaskType.TODO_INFER.value == "todo_infer"


def test_backendtype_enum_values():
    assert BackendType.OPENAI.value == "openai"
    assert BackendType.LOCAL.value == "local"


def test_harness_config_defaults():
    config = HarnessConfig()
    assert config.default_backend == BackendType.OPENAI
    assert config.cache_ttl == 300
    assert config.rate_limit_rpm == 10
    assert config.circuit_breaker_threshold == 5
    assert config.max_retries == 1


def test_llm_request_defaults():
    req = LLMRequest(task=TaskType.CHAT)
    assert req.task == TaskType.CHAT
    assert req.max_tokens == 512
    assert req.temperature == 0.1
    assert req.images == []


def test_llm_response_defaults():
    resp = LLMResponse(content="hello")
    assert resp.content == "hello"
    assert resp.success is True
    assert resp.cached is False
    assert resp.cost_usd == 0.0
    assert resp.duration_ms == 0.0


def test_task_routes_has_all_task_types():
    for task in TaskType:
        assert task in TASK_ROUTES, f"Missing route for {task}"
    assert len(TASK_ROUTES) == len(TaskType)


def test_task_routes_structure():
    for task, route in TASK_ROUTES.items():
        assert "priority" in route
        assert "max_tokens" in route
        assert isinstance(route["priority"], list)
        assert isinstance(route["max_tokens"], int)
