"""Tests for ReAct Agent tools."""
import pytest
from unittest.mock import patch, MagicMock


from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatGeneration, ChatResult


class _MockChatModel(BaseChatModel):
    """Stand-in for ChatOpenAI that returns predefined responses in sequence."""

    def __init__(self, responses, **kwargs):
        super().__init__(**kwargs)
        self._responses = list(responses)
        self._call_count = 0

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        result = self._responses[self._call_count % len(self._responses)]
        self._call_count += 1
        return ChatResult(generations=[ChatGeneration(message=result)])

    @property
    def _llm_type(self):
        return "mock-chat"

    @property
    def _identifying_params(self):
        return {}

    def bind(self, **kwargs):
        return self

    def invoke(self, input, config=None, **kwargs):
        result = self._responses[self._call_count % len(self._responses)]
        self._call_count += 1
        return result

    def stream(self, input, config=None, **kwargs):
        result = self._responses[self._call_count % len(self._responses)]
        self._call_count += 1
        yield result

    def transform(self, input, config=None, **kwargs):
        for chunk in input:
            yield from self.stream(chunk, config=config, **kwargs)


class TestAgentTools:
    def test_get_tools_returns_list(self):
        from web.src.agent.tools import get_tools
        tools = get_tools()
        assert len(tools) >= 5
        for t in tools:
            assert callable(t)
            assert hasattr(t, 'name')
            assert hasattr(t, 'description')

    @patch('web.src.agent.tools.fetch_today_activities')
    def test_get_today_activities_tool(self, mock_fetch):
        mock_fetch.return_value = '[{"activity":"coding","duration_s":3600}]'
        from web.src.agent.tools import get_tools
        tools = {t.name: t for t in get_tools()}
        result = tools['get_today_activities'].invoke({})
        assert 'coding' in result
        mock_fetch.assert_called_once()

    @patch('web.src.agent.tools.retrieval_semantic_search')
    def test_semantic_search_tool(self, mock_search):
        mock_search.return_value = '[{"activity":"coding","score":0.95}]'
        from web.src.agent.tools import get_tools
        tools = {t.name: t for t in get_tools()}
        result = tools['semantic_search'].invoke({"query": "写代码", "top_k": 3})
        assert 'coding' in result
        mock_search.assert_called_once_with("写代码", top_k=3)

    def test_get_tool_names(self):
        from web.src.agent.tools import get_tools
        names = [t.name for t in get_tools()]
        expected = [
            "get_today_activities",
            "get_activities_by_date",
            "semantic_search",
            "get_statistics",
            "get_periodic_summaries",
            "get_conversation_history",
        ]
        for name in expected:
            assert name in names, f"Missing tool: {name}"

    @patch('web.src.agent.tools.fetch_activities_by_date')
    def test_get_activities_by_date_tool(self, mock_fetch):
        mock_fetch.return_value = '[{"activity":"reading","duration_s":1800}]'
        from web.src.agent.tools import get_tools
        tools = {t.name: t for t in get_tools()}
        result = tools['get_activities_by_date'].invoke({"start_date": "2025-01-01", "end_date": "2025-01-07"})
        assert 'reading' in result
        mock_fetch.assert_called_once()

    @patch('web.src.db.get_conn')
    def test_get_statistics_tool(self, mock_get_conn):
        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, key: {'count': 42, 'activities': 5, 'duration': 7200}[key]
        mock_get_conn.return_value.execute.return_value.fetchone.return_value = mock_row
        from web.src.agent.tools import get_tools
        tools = {t.name: t for t in get_tools()}
        result = tools['get_statistics'].invoke({"metric": "events"})
        assert '42' in result
        mock_get_conn.assert_called_once()

    @patch('web.src.db.get_conn')
    def test_get_statistics_tool_metric(self, mock_get_conn):
        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, key: {'count': 10, 'activities': 3, 'duration': 3600}[key]
        mock_get_conn.return_value.execute.return_value.fetchone.return_value = mock_row
        from web.src.agent.tools import get_tools
        tools = {t.name: t for t in get_tools()}

        result_duration = tools['get_statistics'].invoke({"metric": "duration"})
        assert '3600' in result_duration
        assert '事件' not in result_duration

        result_all = tools['get_statistics'].invoke({})
        assert '事件数量' in result_all
        assert '活动类型' in result_all
        assert '总时长' in result_all

    @patch('web.src.db.get_conn')
    def test_get_periodic_summaries_tool(self, mock_get_conn):
        class MockRow:
            def __getitem__(self, key):
                return {'period': 'weekly', 'period_start': '2025-01-01', 'period_end': '2025-01-07', 'summary': 'Some summary'}[key]
            def keys(self):
                return ['period', 'period_start', 'period_end', 'summary']
        mock_get_conn.return_value.execute.return_value.fetchall.return_value = [MockRow()]
        from web.src.agent.tools import get_tools
        tools = {t.name: t for t in get_tools()}
        result = tools['get_periodic_summaries'].invoke({"period": "weekly"})
        assert 'Some summary' in result
        mock_get_conn.assert_called_once()

    @patch('web.src.db.get_conn')
    @patch('web.src.agent.tools.load_recent_messages')
    def test_get_conversation_history_tool(self, mock_load, mock_get_conn):
        mock_load.return_value = '[{"role":"user","content":"hello"}]'
        from web.src.agent.tools import get_tools
        tools = {t.name: t for t in get_tools()}
        result = tools['get_conversation_history'].invoke({"limit": 5})
        assert 'hello' in result
        mock_load.assert_called_once()


class TestChatWithAgent:
    @patch('web.src.agent.agent.create_agent')
    def test_chat_with_context_uses_agent(self, mock_create_agent):
        mock_graph = mock_create_agent.return_value
        from langchain_core.messages import AIMessage
        mock_graph.invoke.return_value = {"messages": [AIMessage(content="今天你编程了3小时")]}

        from web.src.llm import chat_with_context
        result = chat_with_context("今天编程了多久")

        mock_create_agent.assert_called_once()
        assert "编程了3小时" in result

    @patch('web.src.agent.agent.create_agent')
    def test_chat_stream_uses_agent(self, mock_create_agent):
        mock_graph = mock_create_agent.return_value
        from langchain_core.messages import AIMessageChunk

        chunks = [
            (AIMessageChunk(content="今"), {}),
            (AIMessageChunk(content="天"), {}),
            (AIMessageChunk(content="编"), {}),
            (AIMessageChunk(content="程了3小时"), {}),
        ]
        mock_graph.stream.return_value = iter(chunks)

        from web.src.llm import chat_with_context_stream
        tokens = list(chat_with_context_stream("今天编程了多久"))

        assert len(tokens) >= 4
        assert "编程了3小时" in "".join(tokens)


class TestAgentLoop:
    @patch('web.src.db.get_conn')
    @patch('web.src.chat_memory.load_recent_messages')
    @patch('web.src.agent.tools.retrieval_semantic_search')
    @patch('web.src.agent.tools.fetch_activities_by_date')
    @patch('web.src.agent.tools.fetch_today_activities')
    @patch('web.src.agent.agent.ChatOpenAI')
    def test_agent_returns_string(self, mock_chat, mock_fetch_today,
                                   mock_fetch_by_date, mock_semantic,
                                   mock_load_msgs, mock_get_conn):
        from langchain_core.messages import AIMessage

        mock_fetch_today.return_value = '[{"activity":"编程","duration_s":3600}]'
        mock_fetch_by_date.return_value = '[{"activity":"编程","duration_s":3600}]'
        mock_semantic.return_value = '[{"activity":"编程","score":0.95}]'
        mock_load_msgs.return_value = '[{"role":"user","content":"hello"}]'
        mock_row = MagicMock()
        mock_row.__getitem__ = lambda self, key: {'count': 42, 'activities': 5, 'duration': 7200}[key]
        mock_get_conn.return_value.execute.return_value.fetchone.return_value = mock_row
        mock_get_conn.return_value.execute.return_value.fetchall.return_value = []

        first = AIMessage(content="", tool_calls=[
            {"name": "get_today_activities", "args": {}, "id": "call_1", "type": "tool_call"}
        ])
        second = AIMessage(content="今天你编程了3600秒")
        mock_chat.return_value = _MockChatModel([first, second])

        from web.src.agent.agent import create_agent
        agent = create_agent()
        result = agent.invoke({"messages": [{"role": "user", "content": "今天编程了多久?"}]})
        messages = result["messages"]
        last_content = ""
        for msg in reversed(messages):
            if isinstance(msg, AIMessage) and msg.content:
                last_content = msg.content
                break
        assert isinstance(last_content, str)
