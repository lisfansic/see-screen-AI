"""LangChain ReAct Agent for chat/RAG layer."""
from collections.abc import Generator
from functools import lru_cache

from langchain.agents import create_agent as create_langchain_agent
from langchain_core.messages import AIMessage, AIMessageChunk
from langchain_openai import ChatOpenAI

from .tools import get_tools

SYSTEM_PROMPT = """You are a desktop activity Q&A assistant. Users ask about their screen activity records, statistics, and daily schedules.

Workflow:
1. Analyze the user's question and determine what information you need
2. In the first round, call ALL potentially relevant tools in parallel
3. Review the returned data and decide if you can answer
4. If data is empty, tell the user honestly
5. If information is insufficient, call additional tools in a second round
6. Answer in Chinese, be concise and accurate

Never fabricate data. If you can't find it, say so."""


@lru_cache(maxsize=1)
def create_agent(model: str = "gpt-4o-mini"):
    tools = get_tools()
    llm = ChatOpenAI(model=model, temperature=0.1)
    return create_langchain_agent(
        model=llm,
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
    )


def run_agent(query: str) -> str:
    try:
        agent = create_agent()
        result = agent.invoke({"messages": [{"role": "user", "content": query}]})
        messages = result["messages"]
        for msg in reversed(messages):
            if isinstance(msg, AIMessage) and msg.content:
                return msg.content
        return "抱歉，无法获取回答内容"
    except Exception as e:
        return f"抱歉，处理请求时出错: {e}"


def stream_agent(query: str) -> Generator[str, None, None]:
    try:
        agent = create_agent()
        for msg, _ in agent.stream(
            {"messages": [{"role": "user", "content": query}]},
            stream_mode="messages",
        ):
            if isinstance(msg, AIMessageChunk) and msg.content:
                yield msg.content
    except Exception as e:
        yield f"抱歉，处理请求时出错: {e}"
