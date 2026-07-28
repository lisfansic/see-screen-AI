from __future__ import annotations

import os
import sys
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from shared.harness.rate_limit import TokenBucket

from ..llm import chat_with_context, chat_with_context_stream
from ..chat_memory import list_messages, save_message
from ..db import get_conn

router = APIRouter(prefix="/api/chat", tags=["chat"])

_chat_bucket: TokenBucket | None = None


def _get_chat_bucket() -> TokenBucket:
    global _chat_bucket
    if _chat_bucket is None:
        rpm = int(os.getenv("CHAT_RATE_LIMIT_RPM", "10"))
        _chat_bucket = TokenBucket(rate=rpm / 60.0, capacity=rpm)
    return _chat_bucket


def _reset_chat_bucket():
    global _chat_bucket
    _chat_bucket = None


def rate_limit():
    bucket = _get_chat_bucket()
    if not bucket.consume(1):
        raise HTTPException(status_code=429, detail="Too many requests. Please wait.")


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    reply: str


@router.post("", response_model=ChatResponse)
def chat(req: ChatRequest, _=Depends(rate_limit)):
    conn = get_conn()
    save_message(conn, "user", req.message)
    ti = time.monotonic()
    reply = chat_with_context(req.message)
    lat = int((time.monotonic() - ti) * 1000)
    save_message(conn, "assistant", reply)
    print(f"[web] [chat_api] POST /api/chat msg_len={len(req.message)} reply_len={len(reply)} total_latency={lat}ms", file=sys.stderr, flush=True)
    return ChatResponse(reply=reply)


@router.get("/messages")
def get_messages():
    conn = get_conn()
    return {"messages": list_messages(conn)}


@router.post("/stream")
def chat_stream(req: ChatRequest, _=Depends(rate_limit)):
    conn = get_conn()
    save_message(conn, "user", req.message)
    ti = time.monotonic()

    def generate():
        nonlocal ti
        full = []
        for token in chat_with_context_stream(req.message):
            full.append(token)
            yield token
        save_message(conn, "assistant", "".join(full))
        lat = int((time.monotonic() - ti) * 1000)
        print(f"[web] [chat_api] POST /api/chat/stream msg_len={len(req.message)} reply_len={len(''.join(full))} total_latency={lat}ms", file=sys.stderr, flush=True)

    return StreamingResponse(generate(), media_type="text/plain")
