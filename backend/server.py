"""FastAPI entry point. Run with: uvicorn backend.server:app --port 8000 --reload"""
from __future__ import annotations

from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass

from . import config  # noqa: F401  (patches sys.path with project root)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import providers

from .routes import chat as chat_routes
from .routes import media as media_routes
from .routes import process as process_routes
from .routes import runs as runs_routes

app = FastAPI(title="Echo backend", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(process_routes.router)
app.include_router(runs_routes.router)
app.include_router(chat_routes.router)
app.include_router(media_routes.router)


@app.get("/api/health")
async def health():
    return {"status": "ok", "provider": providers.resolve_provider()}


@app.on_event("startup")
async def banner():
    active = providers.resolve_provider()
    services = (
        "Groq Whisper + Gemini 2.0 Flash" if active == "fast" else "faster-whisper + Ollama"
    )
    print("=" * 60, flush=True)
    print(f"  Echo backend ready  |  provider = {active}  ({services})", flush=True)
    print("  Endpoints:", flush=True)
    print("    POST /api/process            (file or youtube_url)", flush=True)
    print("    GET  /api/status/{job_id}", flush=True)
    print("    GET  /api/runs", flush=True)
    print("    GET  /api/runs/{run_id}", flush=True)
    print("    POST /api/chat/{run_id}      (SSE)", flush=True)
    print("    POST /api/chat/global        (SSE)", flush=True)
    print("    GET  /api/audio/{run_id}     (Range supported)", flush=True)
    print("=" * 60, flush=True)
