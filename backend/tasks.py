"""Background pipeline: inline-replicates main.process_input with progress hooks."""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import time
import traceback
import uuid
from pathlib import Path
from typing import Optional

from . import config  # noqa: F401  (ensures sys.path is patched first)

import main as core
import providers
import rag
import transcription
from media import detect_source_type, download_youtube_audio
from notes import (
    fallback_notes,
    render_notes_html_document,
    render_notes_html_fragment,
    render_notes_markdown,
)

# job_id -> {stage, progress, message, run_id?, error?}
PROGRESS: dict[str, dict] = {}


def new_job_id() -> str:
    return uuid.uuid4().hex[:12]


def _set(job_id: str, **kw) -> None:
    cur = PROGRESS.get(job_id, {})
    cur.update(kw)
    cur["ts"] = time.time()
    PROGRESS[job_id] = cur


def get_status(job_id: str) -> dict | None:
    return PROGRESS.get(job_id)


async def start_pipeline(
    job_id: str,
    *,
    file_path: Optional[str] = None,
    youtube_url: Optional[str] = None,
    provider: Optional[str] = None,
    whisper_model: str = config.DEFAULT_WHISPER_MODEL,
    ollama_model: str = "",
) -> None:
    _set(job_id, stage="queued", progress=1, message="Queued")
    loop = asyncio.get_event_loop()
    loop.run_in_executor(
        None,
        _run_sync,
        job_id,
        file_path,
        youtube_url,
        provider,
        whisper_model,
        ollama_model,
    )


def _run_sync(
    job_id: str,
    file_path: Optional[str],
    youtube_url: Optional[str],
    provider: Optional[str],
    whisper_model: str,
    ollama_model: str,
) -> None:
    try:
        active = providers.resolve_provider(provider)
        _set(job_id, stage="starting", progress=2, message=f"Provider: {active}")

        source_type = "audio"
        source_name = ""
        working_path: Optional[str] = None
        cleanup: list[str] = []

        if youtube_url:
            _set(job_id, stage="downloading", progress=6, message="Downloading audio from YouTube")
            working_path, title = download_youtube_audio(youtube_url.strip())
            cleanup.append(working_path)
            source_type = "youtube"
            source_name = title
        elif file_path:
            working_path = file_path
            source_type = detect_source_type(file_path)
            source_name = os.path.basename(file_path)
        else:
            raise ValueError("No file or youtube_url provided")

        run_dir = core.create_run_folder(source_name or working_path)
        run_id = run_dir.name
        _set(job_id, run_id=run_id)

        try:
            shutil.copy2(working_path, run_dir / os.path.basename(working_path))
        except Exception:
            pass

        _set(job_id, stage="transcribing", progress=18, message="Preprocessing audio")
        wav = transcription.preprocess_audio_file(working_path)

        _set(job_id, stage="transcribing", progress=30, message=f"Transcribing via {active}")
        segments, duration = providers.transcribe(
            wav,
            whisper_model=whisper_model,
            device="cpu",
            compute_type="int8",
            provider=active,
        )

        transcript_plain = transcription.transcript_text(segments)
        transcript_ts = transcription.transcript_with_timestamps(segments)
        (run_dir / "transcript.txt").write_text(transcript_plain, encoding="utf-8")
        (run_dir / "transcript_timestamped.txt").write_text(transcript_ts, encoding="utf-8")
        try:
            shutil.copy2(wav, run_dir / "audio.wav")
        except Exception:
            pass

        _set(job_id, stage="extracting", progress=62, message="Generating structured notes")
        notes_obj: dict | None
        try:
            notes_obj, _raw = providers.generate_notes(
                transcript_ts, ollama_model=ollama_model, provider=active
            )
            if notes_obj is None:
                notes_obj = fallback_notes("(structured notes failed)", title=source_name)
        except Exception as exc:
            notes_obj = fallback_notes(f"(notes failed: {exc})", title=source_name)

        notes_md = render_notes_markdown(notes_obj)
        (run_dir / "notes.json").write_text(json.dumps(notes_obj, indent=2), encoding="utf-8")
        (run_dir / "notes.md").write_text(notes_md, encoding="utf-8")
        (run_dir / "notes.html").write_text(
            render_notes_html_document(notes_obj), encoding="utf-8"
        )

        core.write_meta(
            run_dir,
            source_type=source_type,
            source_name=source_name,
            whisper_model=(
                whisper_model if active == "local" else "groq:whisper-large-v3"
            ),
            ollama_model=(
                ollama_model if active == "local" else "gemini:gemini-2.0-flash"
            ),
            duration_seconds=duration,
        )

        _set(job_id, stage="indexing", progress=86, message="Indexing for search")
        try:
            chunks = transcription.chunk_segments_for_rag(segments)
            rag.index_run(run_id, source_name, chunks, embed_model=config.DEFAULT_EMBED_MODEL)
        except Exception as exc:
            print(f"[tasks] RAG indexing failed: {exc}", flush=True)

        # Cleanup temp files.
        try:
            os.remove(wav)
        except OSError:
            pass
        for p in cleanup:
            try:
                os.remove(p)
            except OSError:
                pass

        _set(job_id, stage="done", progress=100, message="Complete")
    except Exception as exc:
        traceback.print_exc()
        _set(job_id, stage="failed", progress=0, message=str(exc), error=str(exc))
