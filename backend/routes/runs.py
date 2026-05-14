"""GET /api/runs, GET /api/runs/:run_id."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException

from .. import config
from notes import render_notes_html_fragment

router = APIRouter()


@router.get("/api/runs")
async def list_runs():
    out: list[dict] = []
    if not config.RUNS_DIR.exists():
        return out
    for p in sorted(config.RUNS_DIR.iterdir(), reverse=True):
        if not p.is_dir() or p.name.startswith("."):
            continue
        meta_path = p / "meta.json"
        if not meta_path.exists():
            out.append({
                "run_id": p.name,
                "title": p.name,
                "created_at": None,
                "source_type": "audio",
                "duration_seconds": 0.0,
            })
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            meta = {}
        out.append({
            "run_id": meta.get("run_id") or p.name,
            "title": meta.get("source_name") or p.name,
            "created_at": meta.get("created_at"),
            "source_type": meta.get("source_type", "audio"),
            "duration_seconds": float(meta.get("duration_seconds") or 0.0),
        })
    return out


@router.get("/api/runs/{run_id}")
async def get_run(run_id: str):
    rd = config.RUNS_DIR / run_id
    if not rd.exists():
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")

    meta = {}
    meta_path = rd / "meta.json"
    if meta_path.exists():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    notes_obj = None
    notes_html = ""
    n_json = rd / "notes.json"
    if n_json.exists():
        try:
            notes_obj = json.loads(n_json.read_text(encoding="utf-8"))
            notes_html = render_notes_html_fragment(notes_obj)
        except Exception:
            pass

    transcript = ""
    t = rd / "transcript.txt"
    if t.exists():
        transcript = t.read_text(encoding="utf-8")

    transcript_ts = ""
    t_ts = rd / "transcript_timestamped.txt"
    if t_ts.exists():
        transcript_ts = t_ts.read_text(encoding="utf-8")

    audio_url = f"/api/audio/{run_id}" if (rd / "audio.wav").exists() else None

    return {
        "run_id": run_id,
        "meta": meta,
        "notes": notes_obj,
        "notes_html": notes_html,
        "transcript": transcript,
        "transcript_timestamped": transcript_ts,
        "audio_url": audio_url,
    }
