from __future__ import annotations

import os
import re
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

from ..text_utils import parse_frontmatter

_USER_AGENT = {"User-Agent": "GameDevRag/0.1 (local-first knowledge ingestion)"}
_TAG_RE = re.compile(r"<[^>]+>")
_TIME_RE = re.compile(r"(\d{2}:\d{2}:\d{2}\.\d{3})")


def parse_vtt(vtt_text: str) -> str:
    """Parse WebVTT captions into deduplicated plain text keeping [hh:mm:ss] timestamps."""
    blocks = re.split(r"\n\s*\n", vtt_text)
    lines: list[str] = []
    for block in blocks:
        cue_lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not cue_lines or cue_lines[0].startswith("WEBVTT"):
            continue
        timing = next((ln for ln in cue_lines if "-->" in ln), "")
        spoken = [_TAG_RE.sub("", ln) for ln in cue_lines if "-->" not in ln and not ln.isdigit()]
        spoken = [s for s in spoken if s]
        if not spoken:
            continue
        time_match = _TIME_RE.search(timing)
        stamp = f"[{time_match.group(1)[:8]}]" if time_match else ""
        for sentence in spoken:
            if lines and (sentence == lines[-1] or sentence in lines[-1] or lines[-1].endswith(sentence)):
                continue
            lines.append(f"{stamp} {sentence}".strip())
    return "\n".join(lines)


def _format_ts(seconds: float) -> str:
    total = int(seconds)
    return f"{total // 3600:02d}:{(total % 3600) // 60:02d}:{total % 60:02d}"


def fetch_youtube_transcript(url: str, *, cache_dir: Path | None = None, whisper_fallback: bool = True) -> str:
    """Fetch YouTube captions via yt-dlp with optional local faster-whisper fallback."""
    match = re.search(r"[?&]v=([\w-]{6,})", url)
    video_id = match.group(1) if match else re.sub(r"\W+", "_", url)[-40:]
    if cache_dir is not None:
        cache_path = cache_dir / f"{video_id}.txt"
        if cache_path.exists() and cache_path.stat().st_size > 200:
            return cache_path.read_text(encoding="utf-8", errors="ignore")
    else:
        cache_path = None

    import yt_dlp

    with tempfile.TemporaryDirectory() as tmp:
        outtmpl = str(Path(tmp) / "%(id)s.%(ext)s")
        opts = {
            "skip_download": True,
            "writeautomaticsub": True,
            "writesubtitles": True,
            "subtitleslangs": ["en-orig", "en", "vi"],
            "subtitlesformat": "vtt/best",
            "outtmpl": outtmpl,
            "quiet": True,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.extract_info(url, download=True)
        vtt_files = sorted(Path(tmp).glob("*.vtt"))
        if vtt_files:
            text = parse_vtt(vtt_files[0].read_text(encoding="utf-8", errors="ignore"))
        elif whisper_fallback:
            text = _transcribe_youtube_whisper(url)
        else:
            raise RuntimeError(f"No subtitles available for {url} and whisper_fallback=False")

    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(text, encoding="utf-8")
    return text


def _transcribe_youtube_whisper(url: str) -> str:
    import av
    import numpy as np
    import yt_dlp
    from faster_whisper import WhisperModel

    model_size = os.environ.get("GAMEDEV_WHISPER_MODEL", "small.en")
    device = os.environ.get("GAMEDEV_WHISPER_DEVICE", "auto")
    compute = "float16" if device == "cuda" else "int8"
    if device == "auto":
        device = "cpu"
        compute = "int8"
    model = WhisperModel(model_size, device=device, compute_type=compute)

    with tempfile.TemporaryDirectory() as tmp:
        outtmpl = str(Path(tmp) / "audio.%(ext)s")
        with yt_dlp.YoutubeDL({"format": "bestaudio/best", "outtmpl": outtmpl, "quiet": True}) as ydl:
            ydl.extract_info(url, download=True)
        audio_files = [
            p for p in Path(tmp).iterdir() if p.suffix.lower() in {".webm", ".m4a", ".mp3", ".opus", ".wav"}
        ]
        if not audio_files:
            raise RuntimeError(f"Failed downloading audio for {url}")
        resampler = av.audio.resampler.AudioResampler(format="fltp", layout="mono", rate=16000)
        pieces: list[Any] = []
        with av.open(str(audio_files[0])) as container:
            for frame in container.decode(audio=0):
                for converted in resampler.resample(frame):
                    pieces.append(converted.to_ndarray()[0])
            for converted in resampler.resample(None):
                pieces.append(converted.to_ndarray()[0])
        audio_array = np.concatenate(pieces).astype(np.float32) if pieces else np.zeros(0, dtype=np.float32)
        segments, _info = model.transcribe(audio_array, beam_size=1, vad_filter=True, language="en")
        return "\n".join(
            f"[{_format_ts(seg.start)}] {seg.text.strip()}" for seg in segments if seg.text.strip()
        )


def fetch_url_markdown(url: str, *, cache_dir: Path | None = None, slug: str | None = None) -> str:
    """Fetch web page, clean Unity .md, or PDF into Markdown/plain text."""
    request = urllib.request.Request(url, headers=_USER_AGENT)
    with urllib.request.urlopen(request, timeout=30) as resp:
        raw = resp.read()
        final_url = resp.geturl()

    if url.endswith(".pdf") or final_url.endswith(".pdf"):
        from io import BytesIO
        from pypdf import PdfReader

        reader = PdfReader(BytesIO(raw))
        text = "\n\n".join((page.extract_text() or "") for page in reader.pages).strip()
    else:
        decoded = raw.decode("utf-8", errors="ignore")
        if url.endswith(".md") or final_url.endswith(".md"):
            _meta, text = parse_frontmatter(decoded)
        else:
            import trafilatura

            text = trafilatura.extract(decoded, output_format="markdown", include_tables=True) or ""
            if not text:
                text = trafilatura.extract(decoded) or ""
            if not text.strip():
                raise RuntimeError(f"Trafilatura failed to extract content from {url}")

    text = text.strip()
    if cache_dir is not None and slug:
        cache_dir.mkdir(parents=True, exist_ok=True)
        (cache_dir / f"{slug}.md").write_text(text, encoding="utf-8")
    return text
