"""
All document loaders in one place.

  load_pdf    — PDFs, one KnowledgeDocument per page
  load_slides — PPTX, one KnowledgeDocument per slide
  load_media  — video/audio transcribed with Whisper
  load_image  — JPG/PNG/… described by Ollama vision model (llava) or Pillow
  load_html   — local HTML file OR live URL (scraped with httpx + BeautifulSoup)
"""
from __future__ import annotations

import base64
import re
from pathlib import Path

import httpx

from app.ingestion.transcription import ensure_transcript, transcript_cache_path
from app.models.schemas import KnowledgeDocument, SourceType


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------

def load_pdf(path: str, title: str | None = None) -> list[KnowledgeDocument]:
    file_path = Path(path)
    try:
        from pypdf import PdfReader  # type: ignore

        pages: list[KnowledgeDocument] = []
        for idx, page in enumerate(PdfReader(str(file_path)).pages, start=1):
            content = (page.extract_text() or "").strip()
            if content:
                pages.append(KnowledgeDocument(
                    doc_id=f"{file_path.stem}-page-{idx}",
                    source_type=SourceType.pdf,
                    source_uri=str(file_path),
                    title=title or file_path.stem,
                    section=f"page-{idx}",
                    timestamp_or_page=str(idx),
                    content=content,
                    metadata={"page": idx},
                ))
        if pages:
            return pages
    except Exception:
        pass

    return [KnowledgeDocument(
        doc_id=file_path.stem,
        source_type=SourceType.pdf,
        source_uri=str(file_path),
        title=title or file_path.stem,
        content=file_path.read_text(encoding="utf-8", errors="ignore"),
        metadata={},
    )]


# ---------------------------------------------------------------------------
# Slides (PPTX)
# ---------------------------------------------------------------------------

def load_slides(path: str, title: str | None = None) -> list[KnowledgeDocument]:
    file_path = Path(path)
    if file_path.suffix.lower() == ".pptx":
        return _load_pptx(file_path, title)
    if file_path.suffix.lower() == ".pdf":
        docs = load_pdf(path, title=title)
        for doc in docs:
            doc.source_type = SourceType.slides
        return docs
    return [KnowledgeDocument(
        doc_id=file_path.stem,
        source_type=SourceType.slides,
        source_uri=str(file_path),
        title=title or file_path.stem,
        content=file_path.read_text(encoding="utf-8", errors="ignore"),
        metadata={},
    )]


def _load_pptx(file_path: Path, title: str | None) -> list[KnowledgeDocument]:
    try:
        from pptx import Presentation  # type: ignore

        docs: list[KnowledgeDocument] = []
        for idx, slide in enumerate(Presentation(str(file_path)).slides, start=1):
            bits = [getattr(shape, "text", "").strip() for shape in slide.shapes]
            content = "\n".join(b for b in bits if b).strip()
            if content:
                docs.append(KnowledgeDocument(
                    doc_id=f"{file_path.stem}-slide-{idx}",
                    source_type=SourceType.slides,
                    source_uri=str(file_path),
                    title=title or file_path.stem,
                    section=f"slide-{idx}",
                    timestamp_or_page=str(idx),
                    content=content,
                    metadata={"slide": idx},
                ))
        if docs:
            return docs
    except Exception:
        pass

    return [KnowledgeDocument(
        doc_id=file_path.stem,
        source_type=SourceType.slides,
        source_uri=str(file_path),
        title=title or file_path.stem,
        content=file_path.read_text(encoding="utf-8", errors="ignore"),
        metadata={},
    )]


# ---------------------------------------------------------------------------
# Video / Audio (Whisper transcription)
# ---------------------------------------------------------------------------

_MEDIA_SUFFIXES = {".mp3", ".wav", ".m4a", ".mp4", ".mov", ".m4v", ".webm", ".mkv"}


def load_media(
    path: str,
    source_type: SourceType,
    title: str | None = None,
    *,
    whisper_model: str = "base",
    whisper_device: str = "cpu",
    enable_transcription: bool = True,
) -> list[KnowledgeDocument]:
    file_path = Path(path)
    transcript_path = transcript_cache_path(file_path)

    if not transcript_path.exists():
        if not enable_transcription:
            raise FileNotFoundError(
                f"No transcript for {file_path.name}. "
                f"Expected {transcript_path.name} or set enable_transcription=True."
            )
        transcript_path = ensure_transcript(file_path, model_name=whisper_model, device=whisper_device)

    text = transcript_path.read_text(encoding="utf-8", errors="ignore")
    segments = _parse_segments(text, file_path.stem)

    if segments:
        return [KnowledgeDocument(
            doc_id=seg["doc_id"],
            source_type=source_type,
            source_uri=str(file_path),
            title=title or file_path.stem,
            section=seg["section"],
            timestamp_or_page=seg["timestamp"],
            content=seg["content"],
            metadata={"timestamp": seg["timestamp"], "media_type": source_type.value,
                      "transcript_path": str(transcript_path)},
        ) for seg in segments]

    return [KnowledgeDocument(
        doc_id=file_path.stem,
        source_type=source_type,
        source_uri=str(file_path),
        title=title or file_path.stem,
        content=text,
        metadata={"media_type": source_type.value, "transcript_path": str(transcript_path)},
    )]


def _parse_segments(text: str, stem: str) -> list[dict[str, str]]:
    segments: list[dict[str, str]] = []
    for idx, line in enumerate(l.strip() for l in text.splitlines() if l.strip()):
        if line.startswith("[") and "]" in line:
            ts, _, content = line.partition("]")
            content = content.strip()
            if content:
                segments.append({
                    "doc_id": f"{stem}-segment-{idx}",
                    "section": f"segment-{idx}",
                    "timestamp": ts[1:].strip(),
                    "content": content,
                })
    return segments


# ---------------------------------------------------------------------------
# Image (Ollama vision → Pillow fallback)
# ---------------------------------------------------------------------------

def load_image(
    path: str,
    title: str | None = None,
    *,
    ollama_base_url: str = "http://localhost:11434",
    vision_model: str = "llava",
    timeout_seconds: int = 60,
) -> list[KnowledgeDocument]:
    file_path = Path(path)
    description = _ollama_vision(file_path, ollama_base_url, vision_model, timeout_seconds)
    if not description:
        description = _pillow_description(file_path)
    return [KnowledgeDocument(
        doc_id=file_path.stem,
        source_type=SourceType.image,
        source_uri=str(file_path),
        title=title or file_path.stem,
        section="image",
        content=description,
        metadata={"file": file_path.name, "extension": file_path.suffix.lower()},
    )]


def _ollama_vision(file_path: Path, base_url: str, model: str, timeout: int) -> str:
    try:
        b64 = base64.b64encode(file_path.read_bytes()).decode()
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                f"{base_url.rstrip('/')}/api/generate",
                json={
                    "model": model,
                    "prompt": (
                        "You are building a prompt engineering knowledge base. "
                        "Describe this image in detail: any visible text, diagrams, "
                        "prompt examples, model outputs, or workflow illustrations."
                    ),
                    "images": [b64],
                    "stream": False,
                },
            )
            resp.raise_for_status()
            text = (resp.json().get("response") or "").strip()
            if text:
                return f"[Image: {file_path.name}]\n{text}"
    except Exception:
        pass
    return ""


def _pillow_description(file_path: Path) -> str:
    parts = [f"Image file: {file_path.name}"]
    try:
        from PIL import Image  # type: ignore

        with Image.open(str(file_path)) as img:
            parts.append(
                f"Format: {img.format or file_path.suffix.lstrip('.').upper()}, "
                f"Size: {img.width}x{img.height} px, Mode: {img.mode}"
            )
            for key in ("comment", "description", "title", "caption"):
                val = (img.info or {}).get(key)
                if val:
                    text = val.decode("utf-8", errors="ignore") if isinstance(val, bytes) else str(val)
                    if text.strip():
                        parts.append(f"{key.capitalize()}: {text.strip()}")
    except Exception:
        parts.append(f"Extension: {file_path.suffix}")
    return "\n".join(parts)


# ---------------------------------------------------------------------------
# HTML / Web — local file OR live URL scraping
# ---------------------------------------------------------------------------

def load_html(
    path: str,
    title: str | None = None,
    *,
    timeout_seconds: int = 30,
) -> list[KnowledgeDocument]:
    """Accept a local file path or an http(s):// URL."""
    if path.startswith(("http://", "https://")):
        return _scrape_url(path, title=title, timeout_seconds=timeout_seconds)
    return _load_file(path, title=title)


def _scrape_url(url: str, title: str | None, timeout_seconds: int) -> list[KnowledgeDocument]:
    try:
        with httpx.Client(timeout=timeout_seconds, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": "PromptRAG-Scraper/1.0"})
            resp.raise_for_status()
            raw_html = resp.text
    except Exception as exc:
        raise RuntimeError(f"Failed to fetch {url}: {exc}") from exc

    extracted_title, content = _parse_html(raw_html)
    slug = re.sub(r"[^a-z0-9]+", "-", url.split("//", 1)[-1].lower()).strip("-")[:60]
    return [KnowledgeDocument(
        doc_id=slug,
        source_type=SourceType.web,
        source_uri=url,
        title=title or extracted_title or url,
        content=content or raw_html[:4000],
        metadata={"url": url},
    )]


def _load_file(path: str, title: str | None) -> list[KnowledgeDocument]:
    file_path = Path(path)
    raw_html = file_path.read_text(encoding="utf-8", errors="ignore")
    extracted_title, content = _parse_html(raw_html)
    return [KnowledgeDocument(
        doc_id=file_path.stem,
        source_type=SourceType.web,
        source_uri=str(file_path),
        title=title or extracted_title or file_path.stem,
        content=content or raw_html,
        metadata={"file": file_path.name},
    )]


def _parse_html(html: str) -> tuple[str, str]:
    """Return (page title, clean body text). Uses BeautifulSoup when available."""
    try:
        from bs4 import BeautifulSoup  # type: ignore

        soup = BeautifulSoup(html, "html.parser")
        title_tag = soup.find("title")
        page_title = title_tag.get_text(strip=True) if title_tag else ""
        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
            tag.decompose()
        parts = [
            elem.get_text(separator=" ", strip=True)
            for elem in soup.find_all(["h1", "h2", "h3", "h4", "p", "li", "pre", "blockquote", "td"])
            if len(elem.get_text(strip=True)) > 30
        ]
        return page_title, "\n\n".join(parts)

    except ImportError:
        # Regex fallback when beautifulsoup4 is not installed
        title_m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        page_title = title_m.group(1).strip() if title_m else ""
        clean = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()
        return page_title, clean
