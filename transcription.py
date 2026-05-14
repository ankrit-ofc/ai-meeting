"""Audio preprocessing, transcription, and chunking helpers."""
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass

import imageio_ffmpeg
from faster_whisper import WhisperModel


@dataclass
class Segment:
    start: float
    end: float
    text: str


def preprocess_audio_file(audio_file_path: str) -> str:
    """Convert any audio/video file to 16kHz mono WAV using bundled ffmpeg."""
    output = f"{os.path.splitext(audio_file_path)[0]}_converted.wav"
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = f'"{ffmpeg_exe}" -y -i "{audio_file_path}" -ar 16000 -ac 1 -vn "{output}"'
    subprocess.run(cmd, shell=True, check=True)
    return output


def transcribe(
    wav_path: str,
    model_name: str,
    device: str = "cpu",
    compute_type: str = "int8",
) -> tuple[list[Segment], float]:
    model = WhisperModel(model_name, device=device, compute_type=compute_type)
    segs, info = model.transcribe(wav_path)
    out = [Segment(start=float(s.start), end=float(s.end), text=s.text.strip()) for s in segs]
    duration = float(getattr(info, "duration", 0.0) or 0.0)
    return out, duration


def transcribe_groq(audio_path: str) -> tuple[list[Segment], float]:
    """Transcribe via Groq Whisper API (whisper-large-v3). Same shape as transcribe()."""
    from groq import Groq

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY not set; cannot use fast transcription.")
    client = Groq(api_key=api_key)
    with open(audio_path, "rb") as f:
        resp = client.audio.transcriptions.create(
            file=(os.path.basename(audio_path), f.read()),
            model="whisper-large-v3",
            response_format="verbose_json",
            timestamp_granularities=["segment"],
        )

    def _g(obj, key):
        if isinstance(obj, dict):
            return obj.get(key)
        return getattr(obj, key, None)

    segs_raw = _g(resp, "segments") or []
    out: list[Segment] = []
    for s in segs_raw:
        start = float(_g(s, "start") or 0.0)
        end = float(_g(s, "end") or 0.0)
        text = (_g(s, "text") or "").strip()
        out.append(Segment(start=start, end=end, text=text))
    duration = float(_g(resp, "duration") or 0.0)
    if not duration and out:
        duration = out[-1].end
    return out, duration


def fmt_ts(seconds: float) -> str:
    s = int(round(seconds))
    return f"{s // 60:02d}:{s % 60:02d}"


def transcript_text(segments: list[Segment]) -> str:
    return "\n".join(s.text for s in segments).strip()


def transcript_with_timestamps(segments: list[Segment]) -> str:
    return "\n".join(f"[{fmt_ts(s.start)}] {s.text}" for s in segments).strip()


def chunk_text_words(text: str, chunk_words: int = 2250, overlap: int = 150) -> list[str]:
    """Word-count chunking (~3000 tokens with 200 overlap) for map-reduce summarization."""
    words = text.split()
    if len(words) <= chunk_words:
        return [text]
    chunks: list[str] = []
    step = max(1, chunk_words - overlap)
    i = 0
    while i < len(words):
        piece = words[i : i + chunk_words]
        if not piece:
            break
        chunks.append(" ".join(piece))
        if i + chunk_words >= len(words):
            break
        i += step
    return chunks


def chunk_segments_for_rag(segments: list[Segment], target_words: int = 375) -> list[dict]:
    """Group whisper segments into ~500-token chunks, preserving timestamp ranges."""
    chunks: list[dict] = []
    cur: list[Segment] = []
    cur_words = 0
    for seg in segments:
        n = len(seg.text.split())
        if cur and cur_words + n > target_words:
            chunks.append({
                "text": " ".join(s.text for s in cur),
                "timestamp_start": cur[0].start,
                "timestamp_end": cur[-1].end,
            })
            cur, cur_words = [], 0
        cur.append(seg)
        cur_words += n
    if cur:
        chunks.append({
            "text": " ".join(s.text for s in cur),
            "timestamp_start": cur[0].start,
            "timestamp_end": cur[-1].end,
        })
    return chunks
