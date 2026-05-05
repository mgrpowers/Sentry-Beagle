from __future__ import annotations

import json
import logging
from pathlib import Path

from sqlmodel import Session

from app.classifier import classify_with_llm_fallback
from app.db import get_engine
from app.ingest.extract import extract_from_pdf, needs_vision_fallback
from app.llm.ollama import OllamaClient
from app.llm.vision_pages import ocr_pdf_with_vision
from app.models import DocStatus, Document
from app.parsers.dispatch import parse_document_text

logger = logging.getLogger(__name__)


async def process_document(document_id: str) -> None:
    """Background-safe: opens its own DB session and Ollama client."""
    ollama: OllamaClient | None = None
    try:
        ollama = OllamaClient()
    except Exception:
        logger.info("Ollama client not created (egress validation or httpx); continuing without LLM")

    with Session(get_engine()) as session:
        doc = session.get(Document, document_id)
        if not doc:
            return
        path = Path(doc.stored_path)
        try:
            text, conf = extract_from_pdf(path)
            if needs_vision_fallback(conf):
                if ollama is None:
                    logger.warning("Low extraction confidence but Ollama unavailable; continuing with weak text")
                else:
                    try:
                        text = await ocr_pdf_with_vision(path, ollama)
                        conf = max(conf, 0.75)
                    except Exception as e:
                        logger.warning("Vision OCR failed: %s", e)

            doc_type, c2 = await classify_with_llm_fallback(text, ollama)
            doc.doc_type = doc_type.value
            doc.confidence = max(conf, c2)
            doc.raw_text = text[:500_000]
            parsed = parse_document_text(doc_type, text)
            doc.parsed_json = json.dumps(parsed.to_serializable())
            doc.status = DocStatus.PARSED.value
            doc.error_message = None
        except Exception as e:
            logger.exception("Document processing failed")
            doc.status = DocStatus.FAILED.value
            doc.error_message = str(e)[:2000]
        session.add(doc)
        session.commit()

    if ollama is not None:
        await ollama.aclose()
