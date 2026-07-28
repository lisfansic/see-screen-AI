from __future__ import annotations

import os
import tempfile
import time
from unittest.mock import patch

import numpy as np
import pytest
from pydantic import BaseModel

from shared.harness.cache import SemanticCache
from shared.harness.cost import CostTracker
from shared.harness.harness import LLMHarness
from shared.harness.prompt import get_prompt, PROMPT_TEMPLATES
from shared.harness.types import HarnessConfig, LLMResponse, TaskType


# --- SemanticCache tests ---

class TestSemanticCache:
    @pytest.fixture
    def cache(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            old_data_dir = os.environ.get("DATA_DIR")
            os.environ["DATA_DIR"] = tmpdir
            c = SemanticCache(db_path=tmpdir, ttl=300)
            yield c
            if old_data_dir is not None:
                os.environ["DATA_DIR"] = old_data_dir
            else:
                del os.environ["DATA_DIR"]

    def test_set_and_get(self, cache):
        emb = [0.1, 0.2, 0.3, 0.4, 0.5]
        cache.set(task="vlm_analyze", embedding=emb, response='{"ok": true}', model="gpt-4o")
        result = cache.get(task="vlm_analyze", embedding=emb, threshold=0.98)
        assert result == '{"ok": true}'

    def test_similarity_matching(self, cache):
        emb = [1.0, 0.0, 0.0, 0.0, 0.0]
        cache.set(task="vlm_analyze", embedding=emb, response="similar", model="gpt-4o")
        close_emb = [0.99, 0.01, 0.0, 0.0, 0.0]
        result = cache.get(task="vlm_analyze", embedding=close_emb, threshold=0.98)
        assert result == "similar"

    def test_ttl_expiry(self, cache):
        cache.ttl = 0
        emb = [0.5, 0.5, 0.5, 0.5, 0.5]
        cache.set(task="vlm_analyze", embedding=emb, response="fresh", model="gpt-4o")
        result = cache.get(task="vlm_analyze", embedding=emb, threshold=0.98)
        assert result is None

    def test_miss_no_match(self, cache):
        emb1 = [1.0, 0.0, 0.0, 0.0, 0.0]
        cache.set(task="vlm_analyze", embedding=emb1, response="first", model="gpt-4o")
        emb2 = [0.0, 1.0, 0.0, 0.0, 0.0]
        result = cache.get(task="vlm_analyze", embedding=emb2, threshold=0.98)
        assert result is None

    def test_different_task(self, cache):
        emb = [0.1, 0.2, 0.3, 0.4, 0.5]
        cache.set(task="vlm_analyze", embedding=emb, response="vlm", model="gpt-4o")
        result = cache.get(task="summarize", embedding=emb, threshold=0.98)
        assert result is None


# --- CostTracker tests ---

class TestCostTracker:
    @pytest.fixture
    def tracker(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            old_data_dir = os.environ.get("DATA_DIR")
            os.environ["DATA_DIR"] = tmpdir
            t = CostTracker(db_path=tmpdir)
            yield t
            if old_data_dir is not None:
                os.environ["DATA_DIR"] = old_data_dir
            else:
                del os.environ["DATA_DIR"]

    def test_log_insert(self, tracker):
        tracker.log(
            task="vlm_analyze", model="gpt-4o",
            prompt_tokens=100, completion_tokens=50,
            cost_usd=0.005, cached=False, success=True,
            error_msg="", event_ref="test-001",
        )
        row = tracker.conn.execute("SELECT task, model, prompt_toks, completion_toks, cost_usd, cached, success FROM cost_log").fetchone()
        assert row is not None
        assert row[0] == "vlm_analyze"
        assert row[1] == "gpt-4o"
        assert row[2] == 100
        assert row[3] == 50
        assert row[4] == 0.005
        assert row[5] == 0
        assert row[6] == 1

    def test_log_with_error(self, tracker):
        tracker.log(
            task="vlm_analyze", model="gpt-4o",
            prompt_tokens=0, completion_tokens=0,
            cost_usd=0.0, cached=False, success=False,
            error_msg="timeout", event_ref="",
        )
        row = tracker.conn.execute("SELECT success, error_msg FROM cost_log").fetchone()
        assert row[0] == 0
        assert row[1] == "timeout"

    def test_multiple_logs(self, tracker):
        for i in range(3):
            tracker.log(
                task="chat", model="gpt-4o-mini",
                prompt_tokens=10, completion_tokens=5,
                cost_usd=0.001, cached=False, success=True,
            )
        rows = tracker.conn.execute("SELECT count(*) FROM cost_log").fetchone()
        assert rows[0] == 3

    def test_table_creation(self, tracker):
        tables = tracker.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = [r[0] for r in tables]
        assert "cost_log" in table_names

    def test_index_created(self, tracker):
        indexes = tracker.conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='cost_log'"
        ).fetchall()
        index_names = [r[0] for r in indexes]
        assert "idx_cost_log_task" in index_names


# --- Prompt template tests ---

class TestGetPrompt:
    def test_vlm_analyze(self):
        system, user = get_prompt("vlm_analyze")
        assert "桌面屏幕分析" in system
        assert "activity" in user

    def test_summarize(self):
        system, user = get_prompt("summarize", activities="logged activity data")
        assert "活动记录" in system
        assert "logged activity data" in user

    def test_todo_infer(self):
        system, user = get_prompt("todo_infer", summary="user was coding")
        assert "待办事项" in system
        assert "user was coding" in user

    def test_chat(self):
        system, user = get_prompt("chat", context="browsing web", message="what was I doing?")
        assert "查询助手" in system
        assert "what was I doing?" in user

    def test_unknown_task(self):
        with pytest.raises(ValueError, match="Unknown prompt template"):
            get_prompt("nonexistent_task")

    def test_version_default(self):
        system, user = get_prompt("vlm_analyze")
        assert "vlm_analyze/v1"


# --- LLMHarness tests ---

class TestLLMHarness:
    def test_constructor(self):
        config = HarnessConfig(default_backend="openai", cache_ttl=600)
        harness = LLMHarness(config=config)
        assert harness.config.cache_ttl == 600
        assert harness.openai is not None
        assert harness.local is not None
        assert harness.cache is not None
        assert harness.cost is not None

    def test_constructor_defaults(self):
        harness = LLMHarness()
        assert harness.config.cache_ttl == 300

    def test_backend_failure_raises(self):
        harness = LLMHarness()
        with patch.object(harness._backends[harness.config.default_backend], "execute") as mock_exec:
            mock_exec.return_value = LLMResponse(
                content="", success=False, error_msg="mock failure"
            )
            with pytest.raises(RuntimeError, match="LLM call failed"):
                harness.analyze(task=TaskType.SUMMARIZE)

    def test_successful_analyze_no_schema(self):
        harness = LLMHarness()
        with patch.object(harness._backends[harness.config.default_backend], "execute") as mock_exec:
            mock_exec.return_value = LLMResponse(
                content="test response", success=True, model="gpt-4o",
                prompt_tokens=10, completion_tokens=5, cost_usd=0.001,
            )
            result = harness.analyze(task=TaskType.SUMMARIZE)
            assert result == "test response"

    def test_analyze_with_schema(self):
        class TestSchema(BaseModel):
            name: str
            value: int

        harness = LLMHarness()
        with patch.object(harness._backends[harness.config.default_backend], "execute") as mock_exec:
            mock_exec.return_value = LLMResponse(
                content='{"name": "test", "value": 42}', success=True, model="gpt-4o",
                prompt_tokens=10, completion_tokens=5, cost_usd=0.001,
                parsed={"name": "test", "value": 42},
            )
            result = harness.analyze(task=TaskType.SUMMARIZE, response_schema=TestSchema)
            assert isinstance(result, TestSchema)
            assert result.name == "test"
            assert result.value == 42
