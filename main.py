"""Entry point + pipeline orchestration + Ollama HTTP helpers + run-folder I/O.

Kept under the 600-line ceiling. UI lives in ui.py.
"""
from __future__ import annotations

import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

import requests

import prompts
import providers
import transcription
from notes import (
    fallback_notes,
    parse_notes_json,
    render_notes_html_fragment,
    render_notes_html_document,
    render_notes_markdown,
)

OLLAMA_SERVER_URL = os.environ.get("OLLAMA_SERVER_URL", "http://localhost:11434")
RUNS_DIR = Path(__file__).parent / "runs"
NO_OLLAMA_PLACEHOLDER = "(no Ollama model found)"

# ---------------- Ollama ----------------

def get_available_models() -> list[str]:
    try:
        r = requests.get(f"{OLLAMA_SERVER_URL}/api/tags", timeout=3)
        r.raise_for_status()
        return [m["model"] for m in r.json().get("models", []) if "model" in m]
    except Exception:
        return []


def call_ollama(model_name: str, prompt: str) -> str:
    r = requests.post(
        f"{OLLAMA_SERVER_URL}/api/generate",
        json={"model": model_name, "prompt": prompt, "stream": True},
        headers={"Content-Type": "application/json"},
        stream=True,
        timeout=(5, 600),
    )
    if r.status_code != 200:
        raise RuntimeError(f"Ollama HTTP {r.status_code}: {r.text[:200]}")
    full = ""
    for line in r.iter_lines():
        if not line:
            continue
        try:
            obj = json.loads(line.decode("utf-8"))
        except json.JSONDecodeError:
            continue
        full += obj.get("response", "")
        if obj.get("done"):
            break
    return full


def call_ollama_stream(model_name: str, prompt: str):
    """Yield response tokens as they arrive."""
    r = requests.post(
        f"{OLLAMA_SERVER_URL}/api/generate",
        json={"model": model_name, "prompt": prompt, "stream": True},
        headers={"Content-Type": "application/json"},
        stream=True,
        timeout=(5, 600),
    )
    if r.status_code != 200:
        raise RuntimeError(f"Ollama HTTP {r.status_code}: {r.text[:200]}")
    for line in r.iter_lines():
        if not line:
            continue
        try:
            obj = json.loads(line.decode("utf-8"))
        except json.JSONDecodeError:
            continue
        chunk = obj.get("response", "")
        if chunk:
            yield chunk
        if obj.get("done"):
            break


# ---------------- Summarization (free-text fallback) ----------------

def summarize_chunk(model: str, context: str, text: str) -> str:
    return call_ollama(
        model,
        prompts.SUMMARY_CHUNK_PROMPT.format(
            context=context or "No additional context provided.", text=text
        ),
    )


def merge_summaries(model: str, context: str, partials: list[str]) -> str:
    joined = "\n\n---\n\n".join(
        f"Section {i+1} summary:\n{s}" for i, s in enumerate(partials)
    )
    return call_ollama(
        model,
        prompts.MERGE_SUMMARIES_PROMPT.format(
            context=context or "No additional context provided.", joined=joined
        ),
    )


def summarize_transcript(model: str, context: str, transcript: str) -> str:
    chunks = transcription.chunk_text_words(transcript)
    if len(chunks) == 1:
        return summarize_chunk(model, context, chunks[0])
    partials = [summarize_chunk(model, context, c) for c in chunks]
    return merge_summaries(model, context, partials)


# ---------------- Structured notes ----------------

def extract_structured_notes(
    model: str, transcript_with_ts: str, max_retries: int = 2
) -> tuple[dict | None, str]:
    """Returns (notes_or_None, raw_response)."""
    feedback = ""
    last_raw = ""
    for _ in range(max_retries + 1):
        prompt = prompts.build_structured_notes_prompt(transcript_with_ts, feedback)
        last_raw = call_ollama(model, prompt)
        notes, err = parse_notes_json(last_raw)
        if notes is not None:
            return notes, last_raw
        feedback = err
    return None, last_raw


# ---------------- Run folder I/O ----------------

def slugify(name: str) -> str:
    base = os.path.splitext(os.path.basename(name))[0]
    base = base.replace(" ", "_")
    base = re.sub(r"[^a-zA-Z0-9_-]", "", base)
    base = base.strip("_-")[:40]
    return base or "run"


def create_run_folder(source_name: str) -> Path:
    RUNS_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    d = RUNS_DIR / f"{ts}_{slugify(source_name)}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_meta(run_dir: Path, **fields) -> None:
    meta = {
        "run_id": run_dir.name,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source_type": fields.get("source_type", "audio"),
        "source_name": fields.get("source_name", ""),
        "whisper_model": fields.get("whisper_model", ""),
        "ollama_model": fields.get("ollama_model", ""),
        "duration_seconds": float(fields.get("duration_seconds", 0.0) or 0.0),
    }
    (run_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


def list_runs() -> list[tuple[str, str]]:
    if not RUNS_DIR.exists():
        return []
    out: list[tuple[str, str]] = []
    for p in sorted(RUNS_DIR.iterdir(), reverse=True):
        if not p.is_dir() or p.name.startswith("."):
            continue
        label = p.name
        meta_path = p / "meta.json"
        if meta_path.exists():
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                src = meta.get("source_name") or ""
                if src:
                    label = f"{p.name}  -  {src}"
            except Exception:
                pass
        out.append((label, p.name))
    return out


def load_run(run_id: str | None) -> dict:
    """Load all artifacts for a run from disk. Returns a dict suitable for the UI."""
    blank = {
        "summary": "", "transcript": "", "transcript_path": None,
        "notes_html": "", "notes_md": "", "notes_md_path": None,
        "notes_html_path": None, "audio_path": None, "run_id": "",
    }
    if not run_id:
        return blank
    rd = RUNS_DIR / run_id
    if not rd.exists():
        return {**blank, "summary": f"Run not found: {run_id}"}
    out = dict(blank)
    out["run_id"] = run_id
    t = rd / "transcript.txt"
    if t.exists():
        out["transcript"] = t.read_text(encoding="utf-8")
        out["transcript_path"] = str(t)
    n_md = rd / "notes.md"
    if n_md.exists():
        out["notes_md"] = n_md.read_text(encoding="utf-8")
        out["notes_md_path"] = str(n_md)
    n_html = rd / "notes.html"
    if n_html.exists():
        out["notes_html_path"] = str(n_html)
    n_json = rd / "notes.json"
    if n_json.exists():
        try:
            obj = json.loads(n_json.read_text(encoding="utf-8"))
            if isinstance(obj, dict) and "tldr" in obj:
                out["notes_html"] = render_notes_html_fragment(obj)
                out["summary"] = obj.get("tldr", "")
            elif isinstance(obj, dict) and "summary" in obj:
                out["summary"] = obj["summary"]
        except Exception:
            pass
    if not out["summary"] and out["notes_md"]:
        out["summary"] = out["notes_md"][:1500]
    wav = rd / "audio.wav"
    if wav.exists():
        out["audio_path"] = str(wav)
    return out


# ---------------- Pipeline ----------------

def process_input(
    file_path: str | None,
    youtube_url: str,
    context: str,
    whisper_model: str,
    ollama_model: str,
    use_gpu: bool,
    embed_model: str,
    provider: str | None = None,
):
    """End-to-end pipeline: returns a dict with all UI-relevant artifacts."""
    if not file_path and not youtube_url:
        return {"error": "Provide a file or a YouTube URL.", **load_run(None)}

    active_provider = providers.resolve_provider(provider)

    # Resolve source.
    source_type = "audio"
    source_name = ""
    working_path = None
    cleanup_paths: list[str] = []

    if file_path:
        working_path = file_path
        from media import detect_source_type
        source_type = detect_source_type(file_path)
        source_name = os.path.basename(file_path)
    else:
        try:
            from media import download_youtube_audio
            working_path, title = download_youtube_audio(youtube_url.strip())
            cleanup_paths.append(working_path)
            source_type = "youtube"
            source_name = title
        except Exception as exc:
            return {"error": f"YouTube download failed: {exc}", **load_run(None)}

    run_dir = create_run_folder(source_name or working_path)
    try:
        shutil.copy2(working_path, run_dir / os.path.basename(working_path))
    except Exception:
        pass

    # Transcribe.
    try:
        wav = transcription.preprocess_audio_file(working_path)
    except Exception as exc:
        return {"error": f"Audio preprocessing failed: {exc}", **load_run(None)}

    device, compute_type = ("cuda", "float16") if use_gpu else ("cpu", "int8")
    try:
        segments, duration = providers.transcribe(
            wav,
            whisper_model=whisper_model,
            device=device,
            compute_type=compute_type,
            provider=active_provider,
        )
    except Exception as exc:
        # Local GPU fall back to CPU. Fast path has no GPU concept.
        if active_provider == "local" and use_gpu:
            try:
                segments, duration = providers.transcribe(
                    wav,
                    whisper_model=whisper_model,
                    device="cpu",
                    compute_type="int8",
                    provider="local",
                )
            except Exception as exc2:
                return {"error": f"Transcription failed: {exc2}", **load_run(None)}
        else:
            return {"error": f"Transcription failed: {exc}", **load_run(None)}

    transcript_plain = transcription.transcript_text(segments)
    transcript_ts = transcription.transcript_with_timestamps(segments)
    (run_dir / "transcript.txt").write_text(transcript_plain, encoding="utf-8")
    (run_dir / "transcript_timestamped.txt").write_text(transcript_ts, encoding="utf-8")
    # Save the converted wav as a stable playback path.
    try:
        shutil.copy2(wav, run_dir / "audio.wav")
    except Exception:
        pass

    is_real_model = bool(ollama_model) and ollama_model != NO_OLLAMA_PLACEHOLDER
    notes_obj: dict | None = None
    notes_md = ""
    notes_html = ""
    summary_for_ui = ""
    notes_status = ""

    if active_provider == "local" and not is_real_model:
        notes_status = (
            "No Ollama model selected. Start `ollama serve` and pull a model, then refresh."
        )
        notes_obj = fallback_notes(
            "(no LLM available - transcript saved without notes)", title=source_name
        )
    else:
        # Try structured first; fall back to plain summary on local failure.
        try:
            notes_obj, _raw = providers.generate_notes(
                transcript_ts, ollama_model=ollama_model, provider=active_provider
            )
            if notes_obj is None:
                notes_status = "Structured extraction failed after retries; using plain summary."
                if active_provider == "local":
                    try:
                        plain = summarize_transcript(ollama_model, context, transcript_plain)
                    except Exception as exc:
                        plain = f"Summarization failed: {exc}"
                else:
                    plain = "(structured notes failed; transcript saved)"
                notes_obj = fallback_notes(plain, title=source_name)
        except requests.exceptions.ConnectionError:
            notes_status = (
                f"Could not reach Ollama at {OLLAMA_SERVER_URL}. "
                "Transcript saved; notes unavailable."
            )
            notes_obj = fallback_notes(
                "(Ollama unreachable - transcript saved without notes)", title=source_name
            )
        except Exception as exc:
            notes_status = f"Notes generation failed: {exc}"
            notes_obj = fallback_notes(
                f"(Notes generation error: {exc})", title=source_name
            )

    notes_md = render_notes_markdown(notes_obj)
    notes_html = render_notes_html_fragment(notes_obj)
    summary_for_ui = notes_obj.get("tldr") or notes_md[:1500]

    (run_dir / "notes.json").write_text(json.dumps(notes_obj, indent=2), encoding="utf-8")
    (run_dir / "notes.md").write_text(notes_md, encoding="utf-8")
    (run_dir / "notes.html").write_text(
        render_notes_html_document(notes_obj), encoding="utf-8"
    )

    write_meta(
        run_dir,
        source_type=source_type,
        source_name=source_name,
        whisper_model=(whisper_model if active_provider == "local" else "groq:whisper-large-v3"),
        ollama_model=(ollama_model if (active_provider == "local" and is_real_model) else ("gemini:gemini-2.0-flash" if active_provider == "fast" else "")),
        duration_seconds=duration,
    )

    # Index for RAG.
    try:
        import rag
        chunks = transcription.chunk_segments_for_rag(segments)
        rag.index_run(run_dir.name, source_name, chunks, embed_model=embed_model)
    except Exception as exc:
        if not notes_status:
            notes_status = f"RAG indexing failed: {exc}"
        else:
            notes_status += f" | RAG indexing failed: {exc}"

    # Cleanup temp files outside the run folder.
    try:
        os.remove(wav)
    except OSError:
        pass
    for p in cleanup_paths:
        try:
            os.remove(p)
        except OSError:
            pass

    return {
        "run_id": run_dir.name,
        "summary": summary_for_ui,
        "transcript": transcript_plain,
        "transcript_path": str(run_dir / "transcript.txt"),
        "notes_md": notes_md,
        "notes_md_path": str(run_dir / "notes.md"),
        "notes_html": notes_html,
        "notes_html_path": str(run_dir / "notes.html"),
        "audio_path": str(run_dir / "audio.wav") if (run_dir / "audio.wav").exists() else None,
        "status": notes_status or "OK",
        "error": "",
    }


# ---------------- Entry ----------------

if __name__ == "__main__":
    from ui import build_ui
    _active = providers.resolve_provider()
    if _active == "fast":
        print("[startup] PROVIDER = fast  (Groq Whisper + Gemini 2.0 Flash)", flush=True)
    else:
        print("[startup] PROVIDER = local (faster-whisper + Ollama)", flush=True)
    build_ui().launch(server_name="127.0.0.1", share=False, inbrowser=True)
