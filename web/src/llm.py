from __future__ import annotations

import sys
import time

from web.src.agent import run_agent, stream_agent


def chat_with_context(message: str) -> str:
    ti = time.monotonic()
    try:
        reply = run_agent(message)
        lat = int((time.monotonic() - ti) * 1000)
        print(f"[web] [chat] msg_len={len(message)} reply_len={len(reply)} latency={lat}ms", file=sys.stderr, flush=True)
        return reply
    except Exception as e:
        lat = int((time.monotonic() - ti) * 1000)
        print(f"[web] [chat] FAIL msg_len={len(message)} error=\"{e}\" latency={lat}ms", file=sys.stderr, flush=True)
        return f"抱歉，查询失败：{e}"


def chat_with_context_stream(message: str):
    ti = time.monotonic()
    tokens = []
    try:
        for chunk in stream_agent(message):
            tokens.append(chunk)
            yield chunk
        lat = int((time.monotonic() - ti) * 1000)
        reply = "".join(tokens)
        print(f"[web] [chat_stream] msg_len={len(message)} reply_len={len(reply)} latency={lat}ms", file=sys.stderr, flush=True)
    except Exception as e:
        lat = int((time.monotonic() - ti) * 1000)
        print(f"[web] [chat_stream] FAIL msg_len={len(message)} error=\"{e}\" latency={lat}ms", file=sys.stderr, flush=True)
        yield f"抱歉，查询失败：{e}"
