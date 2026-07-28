"""LangChain ReAct Agent for chat/RAG layer."""
from collections.abc import Generator
from functools import lru_cache

from langchain.agents import AgentExecutor, create_openai_tools_agent
from langchain_openai import ChatOpenAI

from .tools import get_tools
from .prompt import get_agent_prompt


@lru_cache(maxsize=1)
def create_agent(model: str = "gpt-4o-mini", max_iterations: int = 2) -> AgentExecutor:
    tools = get_tools()
    llm = ChatOpenAI(model=model, temperature=0.1)
    prompt = get_agent_prompt()
    agent = create_openai_tools_agent(llm, tools, prompt)
    return AgentExecutor(
        agent=agent,
        tools=tools,
        max_iterations=max_iterations,
        verbose=False,
        handle_parsing_errors=True,
    )


def run_agent(query: str) -> str:
    try:
        agent = create_agent()
        result = agent.invoke({"input": query})
        return result.get("output", "抱歉，无法获取回答内容")
    except Exception as e:
        return f"抱歉，处理请求时出错: {e}"


def stream_agent(query: str) -> Generator[str, None, None]:
    try:
        agent = create_agent()
        for chunk in agent.stream({"input": query}):
            if "output" in chunk:
                yield chunk["output"]
    except Exception as e:
        yield f"抱歉，处理请求时出错: {e}"
