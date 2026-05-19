"""Transcribe video/audio files with Whisper (cached as .txt next to the media file)."""

from __future__ import annotations

from pathlib import Path


def transcript_cache_path(media_path: Path) -> Path:
    return media_path.with_suffix(".txt")


def ensure_transcript(
    media_path: Path,
    *,
    model_name: str = "base",
    device: str = "cpu",
    force: bool = False,
) -> Path:
    """
    Return path to a transcript file, creating it via Whisper when missing.

    Raises RuntimeError if transcription is required but dependencies are missing.
    """
    cache = transcript_cache_path(media_path)
    if cache.exists() and not force:
        return cache

    text = transcribe_file(media_path, model_name=model_name, device=device)
    cache.write_text(text, encoding="utf-8")
    return cache


def transcribe_file(
    media_path: Path,
    *,
    model_name: str = "base",
    device: str = "cpu",
) -> str:
    """Transcribe media and return timestamped lines: `[0:00] Hello ...`."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise RuntimeError(
            "Video transcription requires faster-whisper. "
            "Install with: pip install faster-whisper  "
            "Also install ffmpeg: brew install ffmpeg"
        ) from exc

    print(f"Transcribing (Whisper {model_name}): {media_path.name} …")
    model = WhisperModel(model_name, device=device, compute_type="int8")
    segments, _info = model.transcribe(
        str(media_path),
        vad_filter=True,
        word_timestamps=False,
    )

    lines: list[str] = []
    for segment in segments:
        text = (segment.text or "").strip()
        if not text:
            continue
        lines.append(f"[{_format_timestamp(segment.start)}] {text}")

    if not lines:
        raise RuntimeError(f"No speech detected in {media_path}")

    print(f"  Done: {len(lines)} segments transcribed.")
    return "\n".join(lines)


def _format_timestamp(seconds: float) -> str:
    total = int(seconds)
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"
