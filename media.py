"""Source ingestion: file type detection and YouTube download."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import imageio_ffmpeg

AUDIO_EXTS = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".opus", ".aac", ".wma"}
VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".webm", ".avi"}
ACCEPTED_EXTS = sorted(AUDIO_EXTS | VIDEO_EXTS)


def detect_source_type(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext in VIDEO_EXTS:
        return "video"
    if ext in AUDIO_EXTS:
        return "audio"
    return "audio"


def download_youtube_audio(url: str, dest_dir: str | None = None) -> tuple[str, str]:
    """Download audio from a YouTube URL. Returns (file_path, video_title).

    Uses a permissive format fallback chain (m4a → mp3 → bestaudio → best) and
    asks yt-dlp to extract to WAV via ffmpeg. The downstream preprocess_audio_file
    step still normalizes to 16kHz mono regardless.
    """
    try:
        import yt_dlp
    except ImportError as exc:
        raise RuntimeError(
            "yt-dlp not installed. Run `pip install -r requirements.txt`."
        ) from exc

    out_dir = dest_dir or tempfile.mkdtemp(prefix="yt_")
    ffmpeg_dir = str(Path(imageio_ffmpeg.get_ffmpeg_exe()).parent)
    opts = {
        "format": "140/139/251/249/bestaudio/best",
        "outtmpl": os.path.join(out_dir, "%(title).80s.%(ext)s"),
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "ffmpeg_location": ffmpeg_dir,
        "restrictfilenames": True,
    }

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            initial_path = ydl.prepare_filename(info)
            title = info.get("title") or "youtube_audio"
    except yt_dlp.utils.DownloadError as exc:
        # Surface a clean message; strip yt-dlp's ANSI prefix if present.
        msg = str(exc).replace("\033[0;31mERROR:\033[0m", "").strip()
        raise RuntimeError(f"YouTube download failed: {msg}") from exc

    # Postprocessor rewrites the extension. Scan for the file by stem.
    stem = os.path.splitext(os.path.basename(initial_path))[0]
    candidate_exts = (".wav", ".m4a", ".mp3", ".webm", ".opus", ".aac", ".ogg")

    # Prefer the explicit stem match in the expected extensions.
    for ext in candidate_exts:
        candidate = os.path.join(out_dir, stem + ext)
        if os.path.isfile(candidate):
            return candidate, title

    # Fallback: any file in out_dir whose basename starts with the stem.
    try:
        for entry in os.listdir(out_dir):
            full = os.path.join(out_dir, entry)
            if os.path.isfile(full) and entry.startswith(stem):
                return full, title
    except OSError:
        pass

    raise RuntimeError(
        f"yt-dlp downloaded but output file not found at expected path "
        f"(stem={stem!r}, dir={out_dir!r})"
    )
