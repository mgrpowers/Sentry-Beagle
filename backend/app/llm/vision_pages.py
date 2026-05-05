from __future__ import annotations

from pathlib import Path

import fitz

from app.config import settings
from app.llm.ollama import OllamaClient


async def ocr_pdf_with_vision(
    path: Path,
    ollama: OllamaClient,
    *,
    max_pages: int = 8,
) -> str:
    """Render PDF pages to PNG and run local vision model (first N pages)."""
    doc = fitz.open(path)
    parts: list[str] = []
    try:
        n = min(len(doc), max_pages)
        for i in range(n):
            page = doc.load_page(i)
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
            png = pix.tobytes("png")
            text = await ollama.vision_ocr_page(
                settings.ollama_vision_model,
                png,
                hint=f"Page {i + 1} of tax PDF.",
            )
            parts.append(text)
    finally:
        doc.close()
    return "\n\n".join(parts)
