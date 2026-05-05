from __future__ import annotations

import re
from pathlib import Path

import fitz  # pymupdf
import pdfplumber

from app.config import settings


def _text_quality_score(text: str) -> float:
    """Heuristic 0..1: higher = more likely a real text layer."""
    if not text or not text.strip():
        return 0.0
    stripped = text.strip()
    alnum = sum(1 for c in stripped if c.isalnum())
    ratio = alnum / max(len(stripped), 1)
    # Penalize if almost no digits (tax forms usually have $ and digits)
    digits = sum(1 for c in stripped if c.isdigit())
    digit_bonus = min(0.2, digits / max(len(stripped) / 20, 1))
    words = len(re.findall(r"\b\w+\b", stripped))
    word_bonus = min(0.15, words / 200)
    return min(1.0, ratio * 0.85 + digit_bonus + word_bonus)


def extract_text_pdfplumber(path: Path) -> tuple[str, float]:
    parts: list[str] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            t = page.extract_text() or ""
            parts.append(t)
    text = "\n\n".join(parts)
    return text, _text_quality_score(text)


def extract_text_pymupdf(path: Path) -> tuple[str, float]:
    doc = fitz.open(path)
    parts: list[str] = []
    try:
        for page in doc:
            parts.append(page.get_text("text") or "")
    finally:
        doc.close()
    text = "\n\n".join(parts)
    return text, _text_quality_score(text)


def extract_from_pdf(path: Path) -> tuple[str, float]:
    """Return (best_text, confidence). Tries pdfplumber then pymupdf; picks higher score."""
    t1, s1 = extract_text_pdfplumber(path)
    t2, s2 = extract_text_pymupdf(path)
    if s2 > s1:
        return t2, s2
    return t1, s1


def needs_vision_fallback(confidence: float) -> bool:
    return confidence < settings.extraction_low_confidence_threshold
