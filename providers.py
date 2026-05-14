"""Provider seam: dispatches transcription / notes / chat to local or fast backends.

- "local": faster-whisper + Ollama.
- "fast":  Groq Whisper API (transcription) + Google Gemini 2.0 Flash (notes + chat).

RAG embeddings remain local (sentence-transformers) in both modes.

Note: notes.generate_notes_anthropic and the Anthropic chat path remain in the codebase
but are no longer wired here. To switch back to Claude, restore the imports below.
"""
from __future__ import annotations

import os
import sys
from typing import Iterator

from transcription import Segment

GEMINI_MODEL = "gemini-2.0-flash"
GROQ_WHISPER_MODEL = "whisper-large-v3"
DEFAULT_OLLAMA_MODEL = "llama3.2:latest"

VALID_PROVIDERS = ("fast", "local")


def _resolve_ollama_model(model: str) -> str:
    return model or os.environ.get("OLLAMA_MODEL") or DEFAULT_OLLAMA_MODEL


def _has_fast_keys() -> bool:
    return bool(os.environ.get("GROQ_API_KEY") and os.environ.get("GEMINI_API_KEY"))


def resolve_provider(explicit: str | None = None) -> str:
    """Choose provider: explicit arg > PROVIDER env > auto.

    If "fast" is requested but GROQ_API_KEY or GEMINI_API_KEY is missing, downgrade
    to "local" and emit a one-shot warning to stderr.
    """
    chosen = explicit if explicit in VALID_PROVIDERS else (os.environ.get("PROVIDER") or "").strip().lower()
    if chosen not in VALID_PROVIDERS:
        return "fast" if _has_fast_keys() else "local"
    if chosen == "fast" and not _has_fast_keys():
        missing = []
        if not os.environ.get("GROQ_API_KEY"):
            missing.append("GROQ_API_KEY")
        if not os.environ.get("GEMINI_API_KEY"):
            missing.append("GEMINI_API_KEY")
        if not getattr(resolve_provider, "_warned", False):
            print(
                f"[providers] PROVIDER=fast requested but missing: {', '.join(missing)}. "
                "Falling back to local (Whisper + Ollama).",
                file=sys.stderr,
                flush=True,
            )
            resolve_provider._warned = True  # type: ignore[attr-defined]
        return "local"
    return chosen


# ---------------- Transcription ----------------

def transcribe(
    wav_path: str,
    *,
    whisper_model: str,
    device: str,
    compute_type: str,
    provider: str,
) -> tuple[list[Segment], float]:
    if provider == "fast":
        from transcription import transcribe_groq
        return transcribe_groq(wav_path)
    from transcription import transcribe as transcribe_local
    return transcribe_local(wav_path, whisper_model, device=device, compute_type=compute_type)


# ---------------- Structured notes ----------------

def generate_notes(
    transcript_with_ts: str,
    *,
    ollama_model: str,
    provider: str,
    max_retries: int = 2,
) -> tuple[dict | None, str]:
    if provider == "fast":
        from notes import generate_notes_gemini
        return generate_notes_gemini(transcript_with_ts, max_retries=max_retries)
    from main import extract_structured_notes
    return extract_structured_notes(_resolve_ollama_model(ollama_model), transcript_with_ts, max_retries=max_retries)


# ---------------- Chat streaming ----------------

def stream_chat(
    prompt: str,
    *,
    ollama_model: str,
    provider: str,
) -> Iterator[str]:
    """Yield tokens for a single-turn completion."""
    if provider == "fast":
        yield from _stream_chat_gemini(prompt)
        return
    from main import call_ollama_stream
    yield from call_ollama_stream(_resolve_ollama_model(ollama_model), prompt)


def _stream_chat_gemini(prompt: str) -> Iterator[str]:
    """Stream Gemini tokens, robust against safety blocks and empty chunks.

    chunk.text raises ValueError when a candidate has no text part (e.g. blocked
    by safety filters or a non-STOP finish_reason). We pull text out of the
    candidate parts directly so a single bad chunk can't kill the stream.
    """
    import google.generativeai as genai

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set; cannot stream chat in fast mode.")
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(GEMINI_MODEL)

    print(f"[gemini] streaming with model={GEMINI_MODEL}, prompt_len={len(prompt)}", file=sys.stderr, flush=True)

    emitted = 0
    last_finish = None
    last_safety = None
    try:
        response = model.generate_content(prompt, stream=True)
        for chunk in response:
            # Try the safe path: walk candidates → content.parts → text.
            piece = ""
            try:
                for cand in (getattr(chunk, "candidates", None) or []):
                    last_finish = getattr(cand, "finish_reason", last_finish)
                    last_safety = getattr(cand, "safety_ratings", last_safety)
                    content = getattr(cand, "content", None)
                    for part in (getattr(content, "parts", None) or []):
                        t = getattr(part, "text", None)
                        if t:
                            piece += t
            except Exception as inner:
                print(f"[gemini] chunk parts iter error: {inner}", file=sys.stderr, flush=True)
            # Fallback: try .text accessor, swallowing its ValueError.
            if not piece:
                try:
                    t = chunk.text  # may raise ValueError if no text part
                    if t:
                        piece = t
                except Exception:
                    pass
            if piece:
                emitted += len(piece)
                yield piece
    except Exception as exc:
        print(f"[gemini] stream error: {exc!r}", file=sys.stderr, flush=True)
        raise

    print(
        f"[gemini] stream done. chars_emitted={emitted} finish_reason={last_finish} safety={last_safety}",
        file=sys.stderr,
        flush=True,
    )
    if emitted == 0:
        # Surface a visible message instead of an empty bubble.
        yield f"(Gemini returned no text. finish_reason={last_finish}. Try rephrasing the question.)"
