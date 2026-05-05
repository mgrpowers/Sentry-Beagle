from __future__ import annotations

import re

from app.config import settings
from app.llm.ollama import OllamaClient
from app.models import DocType


def classify_from_text(text: str) -> tuple[DocType, float]:
    """Return (doc_type, confidence 0..1) using heuristics on first ~4k chars."""
    sample = (text or "")[:6000].upper()
    scores: list[tuple[DocType, float]] = []

    # W-2: allow "FORM W-2", poor OCR; skip obvious 1095-B health coverage forms
    if "1095-B" not in sample and (
        (re.search(r"\bW-?2\b", sample) and ("WAGE AND TAX" in sample or "STATEMENT" in sample))
        or re.search(r"FORM\s+W[\s\-]*2\b", sample)
        or ("WAGE AND TAX STATEMENT" in sample and re.search(r"\bW\s*2\b", sample))
    ):
        scores.append((DocType.W2, 0.93))
    if "1095-B" in sample or (
        "1095" in sample and "HEALTH COVERAGE" in sample and "1095-A" not in sample
    ):
        scores.append((DocType.INFO_1095_B, 0.9))
    if (
        "E*TRADE" in sample
        or "ETRADE" in sample
        or ("E-TRADE" in sample)
        or ("MORGAN STANLEY" in sample and "LETTER" in sample)
    ) and (
        "1099" in sample
        or "YEAR-END" in sample
        or "TAX INFORMATION" in sample
        or "CONSOLIDATED" in sample
        or "BROKER" in sample
    ):
        scores.append((DocType.BROKER_LETTER, 0.78))
    if "1099-INT" in sample or ("INTEREST INCOME" in sample and "1099" in sample):
        scores.append((DocType.INT1099, 0.85))
    if "1099-DIV" in sample or "DIVIDENDS AND DISTRIBUTIONS" in sample:
        scores.append((DocType.DIV1099, 0.85))
    if "1099-B" in sample or "PROCEEDS FROM BROKER" in sample or "BROKER AND BARTER" in sample:
        scores.append((DocType.B1099, 0.88))
    if "1099-MISC" in sample:
        scores.append((DocType.MISC1099, 0.9))
    if "1099-NEC" in sample:
        scores.append((DocType.NEC1099, 0.9))
    if any(
        x in sample
        for x in (
            "RSU",
            "RESTRICTED STOCK",
            "ESPP",
            "EMPLOYEE STOCK PURCHASE",
            "SUPPLEMENTAL",
            "EQUITY AWARD",
        )
    ):
        scores.append((DocType.RSU_ESPP, 0.7))
    if "FORM 1040" in sample or "U.S. INDIVIDUAL INCOME TAX RETURN" in sample:
        scores.append((DocType.RETURN_1040, 0.82))
    if re.search(r"\bFORM\s+540\b", sample) or "CALIFORNIA" in sample and "INCOME TAX RETURN" in sample:
        scores.append((DocType.RETURN_STATE, 0.75))

    if not scores:
        return DocType.UNKNOWN, 0.2

    scores.sort(key=lambda x: x[1], reverse=True)
    return scores[0]


async def classify_with_llm_fallback(
    text: str,
    ollama: OllamaClient | None,
) -> tuple[DocType, float]:
    """If heuristics are weak, ask local LLM for doc_type."""
    dt, conf = classify_from_text(text)
    if conf >= 0.65 or ollama is None:
        return dt, conf
    snippet = (text or "")[:8000]
    system = (
        "You classify US tax PDF text extracts. Reply JSON only: "
        '{"doc_type": one of '
        "[w2,1099_int,1099_div,1099_b,1099_misc,1099_nec,rsu_espp,return_1040,return_state,"
        "1095_b,broker_letter,unknown], "
        '"confidence": 0-1}'
    )
    user = f"Classify this document text:\n\n{snippet}"
    try:
        data = await ollama.generate_json(
            settings.ollama_classify_model,
            system,
            user,
            temperature=0.0,
        )
        raw = str(data.get("doc_type", "unknown")).lower().replace("-", "_")
        mapping = {
            "w2": DocType.W2,
            "1099_int": DocType.INT1099,
            "1099_div": DocType.DIV1099,
            "1099_b": DocType.B1099,
            "1099_misc": DocType.MISC1099,
            "1099_nec": DocType.NEC1099,
            "rsu_espp": DocType.RSU_ESPP,
            "return_1040": DocType.RETURN_1040,
            "return_state": DocType.RETURN_STATE,
            "1095_b": DocType.INFO_1095_B,
            "broker_letter": DocType.BROKER_LETTER,
        }
        mapped = mapping.get(raw, DocType.UNKNOWN)
        c = float(data.get("confidence", 0.5))
        return mapped, max(conf, c)
    except Exception:
        return dt, conf
