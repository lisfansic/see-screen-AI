import os
import unittest
from unittest import mock

from shared.harness.backends import OpenAIBackend, LocalBackend
from shared.harness.types import LLMRequest, TaskType


class TestOpenAIBackendCost(unittest.TestCase):
    def test_estimate_cost_gpt4o(self):
        backend = OpenAIBackend(api_key="test")
        cost = backend._estimate_cost("gpt-4o", 1000, 500)
        expected = (1000 * 2.50 + 500 * 10.00) / 1_000_000
        self.assertEqual(cost, expected)
        self.assertAlmostEqual(cost, 0.0075)

    def test_estimate_cost_gpt4o_mini(self):
        backend = OpenAIBackend(api_key="test")
        cost = backend._estimate_cost("gpt-4o-mini", 2000, 1000)
        expected = (2000 * 0.15 + 1000 * 0.60) / 1_000_000
        self.assertEqual(cost, expected)
        self.assertAlmostEqual(cost, 0.0009)

    def test_estimate_cost_unknown_model_falls_back_to_gpt4o(self):
        backend = OpenAIBackend(api_key="test")
        cost = backend._estimate_cost("unknown-model", 1000, 500)
        expected = (1000 * 2.50 + 500 * 10.00) / 1_000_000
        self.assertEqual(cost, expected)

    def test_estimate_cost_zero_tokens(self):
        backend = OpenAIBackend(api_key="test")
        self.assertEqual(backend._estimate_cost("gpt-4o", 0, 0), 0.0)

    def test_execute_returns_error_response_when_api_unreachable(self):
        backend = OpenAIBackend(api_key="bad-key", base_url="http://localhost:1")
        req = LLMRequest(task=TaskType.CHAT, user_prompt="hello")
        resp = backend.execute(req)
        self.assertFalse(resp.success)
        self.assertNotEqual(resp.error_msg, "")
        self.assertGreater(resp.duration_ms, 0)


class TestLocalBackend(unittest.TestCase):
    def test_default_endpoint_and_model(self):
        backend = LocalBackend()
        self.assertEqual(backend.endpoint, "http://localhost:11434")
        self.assertEqual(backend.model, "qwen-vl")

    def test_endpoint_from_env(self):
        with mock.patch.dict(os.environ, {"LOCAL_VLM_ENDPOINT": "http://custom:8080"}):
            backend = LocalBackend()
            self.assertEqual(backend.endpoint, "http://custom:8080")

    def test_model_from_env(self):
        with mock.patch.dict(os.environ, {"LOCAL_VLM_MODEL": "llama3"}):
            backend = LocalBackend()
            self.assertEqual(backend.model, "llama3")

    def test_constructor_overrides_env(self):
        with mock.patch.dict(os.environ, {
            "LOCAL_VLM_ENDPOINT": "http://env:11434",
            "LOCAL_VLM_MODEL": "env-model",
        }):
            backend = LocalBackend(endpoint="http://explicit:8080", model="explicit-model")
            self.assertEqual(backend.endpoint, "http://explicit:8080")
            self.assertEqual(backend.model, "explicit-model")

    def test_execute_returns_error_response_when_api_unreachable(self):
        backend = LocalBackend(endpoint="http://localhost:1")
        req = LLMRequest(task=TaskType.CHAT, user_prompt="hello")
        resp = backend.execute(req)
        self.assertFalse(resp.success)
        self.assertNotEqual(resp.error_msg, "")
        self.assertGreater(resp.duration_ms, 0)


if __name__ == "__main__":
    unittest.main()
