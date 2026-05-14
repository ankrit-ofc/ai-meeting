"""POST /api/chat/:run_id and POST /api/chat/global — SSE streaming."""
from __future__ import annotations

import asyncio
import json
import sys
import traceback
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from .. import config

import providers
import prompts as P
import rag

router = APIRouter()


class ChatBody(BaseModel):
    question: str
    provider: Optional[str] = None
    ollama_model: Optional[str] = ""


async def _stream(prompt: str, provider: str, ollama_model: str):
    loop = asyncio.get_event_loop()
    q: asyncio.Queue = asyncio.Queue()
    SENTINEL = object()

    print(f"[chat] starting stream provider={provider}", file=sys.stderr, flush=True)

    def produce():
        try:
            for tok in providers.stream_chat(
                prompt, ollama_model=ollama_model or "", provider=provider
            ):
                # call_soon_threadsafe is the simplest correct way to push from
                # a worker thread onto an asyncio.Queue without awaiting.
                loop.call_soon_threadsafe(q.put_nowait, tok)
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            loop.call_soon_threadsafe(
                q.put_nowait, f"\n\n[chat error: {type(exc).__name__}: {exc}]"
            )
        finally:
            loop.call_soon_threadsafe(q.put_nowait, SENTINEL)

    loop.run_in_executor(None, produce)

    while True:
        item = await q.get()
        if item is SENTINEL:
            yield {"event": "done", "data": "{}"}
            return
        yield {"event": "token", "data": json.dumps({"text": item})}


@router.post("/api/chat/{run_id}")
async def chat_run(run_id: str, body: ChatBody):
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Empty question")
    rd = config.RUNS_DIR / run_id
    if not rd.exists():
        raise HTTPException(status_code=404, detail="Run not found")

    active = providers.resolve_provider(body.provider)
    loop = asyncio.get_event_loop()
    try:
        hits = await loop.run_in_executor(
            None,
            lambda: rag.query(
                body.question, run_id=run_id, k=5, embed_model=config.DEFAULT_EMBED_MODEL
            ),
        )
    except Exception as exc:
        traceback.print_exc(file=sys.stderr)
        async def err_gen():
            yield {"event": "token", "data": json.dumps({"text": f"Retrieval failed: {exc}"})}
            yield {"event": "done", "data": "{}"}
        return EventSourceResponse(err_gen())

    async def gen():
        if not hits:
            yield {"event": "token", "data": json.dumps({"text": "No relevant context found in this run."})}
            yield {"event": "done", "data": "{}"}
            return
        ctx = rag.format_context(hits, include_run=False)
        prompt = P.RAG_PROMPT.format(context=ctx, question=body.question)
        # surface citations metadata first
        yield {
            "event": "citations",
            "data": json.dumps({
                "hits": [
                    {
                        "timestamp_start": h.get("timestamp_start", 0.0),
                        "timestamp_end": h.get("timestamp_end", 0.0),
                        "text": h.get("text", ""),
                    }
                    for h in hits
                ]
            }),
        }
        async for evt in _stream(prompt, active, body.ollama_model or ""):
            yield evt

    return EventSourceResponse(gen())


@router.post("/api/chat/global")
async def chat_global(body: ChatBody):
    if not body.question.strip():
        raise HTTPException(status_code=400, detail="Empty question")

    active = providers.resolve_provider(body.provider)
    loop = asyncio.get_event_loop()
    try:
        hits = await loop.run_in_executor(
            None,
            lambda: rag.query(
                body.question, run_id=None, k=8, embed_model=config.DEFAULT_EMBED_MODEL
            ),
        )
    except Exception as exc:
        traceback.print_exc(file=sys.stderr)
        async def err_gen():
            yield {"event": "token", "data": json.dumps({"text": f"Retrieval failed: {exc}"})}
            yield {"event": "done", "data": "{}"}
        return EventSourceResponse(err_gen())

    async def gen():
        if not hits:
            yield {"event": "token", "data": json.dumps({"text": "No indexed runs match."})}
            yield {"event": "done", "data": "{}"}
            return
        ctx = rag.format_context(hits, include_run=True)
        prompt = P.RAG_GLOBAL_PROMPT.format(context=ctx, question=body.question)
        yield {
            "event": "citations",
            "data": json.dumps({
                "hits": [
                    {
                        "run_id": h.get("run_id", ""),
                        "source_name": h.get("source_name", ""),
                        "timestamp_start": h.get("timestamp_start", 0.0),
                        "text": h.get("text", ""),
                    }
                    for h in hits
                ]
            }),
        }
        async for evt in _stream(prompt, active, body.ollama_model or ""):
            yield evt

    return EventSourceResponse(gen())
