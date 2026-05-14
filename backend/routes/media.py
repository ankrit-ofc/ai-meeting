"""GET /api/audio/:run_id — serves audio.wav with HTTP Range support."""
from __future__ import annotations

import os
import re
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse

from .. import config

router = APIRouter()

CHUNK_SIZE = 1024 * 256


def _iterfile(path: Path, start: int, end: int):
    with open(path, "rb") as f:
        f.seek(start)
        remaining = end - start + 1
        while remaining > 0:
            data = f.read(min(CHUNK_SIZE, remaining))
            if not data:
                break
            remaining -= len(data)
            yield data


@router.get("/api/audio/{run_id}")
async def audio(run_id: str, request: Request, range: str | None = Header(default=None)):
    rd = config.RUNS_DIR / run_id
    path = rd / "audio.wav"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Audio not found")
    file_size = path.stat().st_size

    if not range:
        return FileResponse(
            str(path),
            media_type="audio/wav",
            headers={"Accept-Ranges": "bytes"},
        )

    m = re.match(r"bytes=(\d+)-(\d*)", range)
    if not m:
        raise HTTPException(status_code=416, detail="Invalid Range header")
    start = int(m.group(1))
    end = int(m.group(2)) if m.group(2) else file_size - 1
    end = min(end, file_size - 1)
    if start > end:
        raise HTTPException(status_code=416, detail="Invalid Range")

    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(end - start + 1),
        "Content-Type": "audio/wav",
    }
    return StreamingResponse(
        _iterfile(path, start, end), status_code=206, headers=headers, media_type="audio/wav"
    )
