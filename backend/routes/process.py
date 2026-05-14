"""POST /api/process, GET /api/status/:job_id."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from .. import tasks

router = APIRouter()


class ProcessJSON(BaseModel):
    youtube_url: Optional[str] = None
    provider: Optional[str] = None
    whisper_model: Optional[str] = None
    ollama_model: Optional[str] = None


@router.post("/api/process")
async def process(
    file: Optional[UploadFile] = File(default=None),
    youtube_url: Optional[str] = Form(default=None),
    provider: Optional[str] = Form(default=None),
    whisper_model: Optional[str] = Form(default=None),
    ollama_model: Optional[str] = Form(default=None),
):
    if not file and not youtube_url:
        raise HTTPException(status_code=400, detail="Provide a file or youtube_url")

    saved_path: Optional[str] = None
    if file is not None:
        suffix = Path(file.filename or "upload").suffix or ".bin"
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix, prefix="up_")
        tmp.write(await file.read())
        tmp.close()
        saved_path = tmp.name

    job_id = tasks.new_job_id()
    await tasks.start_pipeline(
        job_id,
        file_path=saved_path,
        youtube_url=youtube_url,
        provider=provider,
        whisper_model=whisper_model or "small",
        ollama_model=ollama_model or "",
    )
    return {"job_id": job_id}


@router.get("/api/status/{job_id}")
async def status(job_id: str):
    s = tasks.get_status(job_id)
    if s is None:
        raise HTTPException(status_code=404, detail="Unknown job")
    return s
