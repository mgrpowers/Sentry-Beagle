from __future__ import annotations

import json
from typing import Any

from sqlmodel import select

from app.models import DocType, Document


def parsed_field_value(fields: dict, key: str) -> float | str | bool | None:
    raw = fields.get(key)
    if raw is None:
        return None
    if isinstance(raw, dict) and "value" in raw:
        return raw["value"]
    return None


def build_case_snapshot(documents: list[Document]) -> dict[str, Any]:
    """Aggregate parsed documents into a JSON-serializable structure for rules + LLM."""
    by_type: dict[str, list[dict]] = {}
    doc_index: list[dict[str, Any]] = []

    for d in documents:
        entry: dict[str, Any] = {
            "id": d.id,
            "doc_type": d.doc_type,
            "filename": d.original_filename,
            "status": d.status,
        }
        if d.parsed_json:
            try:
                parsed = json.loads(d.parsed_json)
            except json.JSONDecodeError:
                parsed = {}
            entry["parsed"] = parsed
            dt = d.doc_type
            by_type.setdefault(dt, []).append({"id": d.id, "parsed": parsed})
        doc_index.append(entry)

    return {
        "documents": doc_index,
        "by_doc_type": by_type,
    }


def sum_w2_wages(documents: list[Document]) -> float:
    total = 0.0
    for d in documents:
        if d.doc_type != DocType.W2.value or not d.parsed_json:
            continue
        data = json.loads(d.parsed_json)
        v = parsed_field_value(data.get("fields", {}), "wages_box1")
        if isinstance(v, (int, float)):
            total += float(v)
    return total


def sum_1099_int_interest(documents: list[Document]) -> float:
    total = 0.0
    for d in documents:
        if d.doc_type != DocType.INT1099.value or not d.parsed_json:
            continue
        data = json.loads(d.parsed_json)
        v = parsed_field_value(data.get("fields", {}), "interest_box1")
        if isinstance(v, (int, float)):
            total += float(v)
    return total


def sum_1099_div_ordinary(documents: list[Document]) -> float:
    total = 0.0
    for d in documents:
        if d.doc_type != DocType.DIV1099.value or not d.parsed_json:
            continue
        data = json.loads(d.parsed_json)
        v = parsed_field_value(data.get("fields", {}), "ordinary_dividends_1a")
        if isinstance(v, (int, float)):
            total += float(v)
    return total


def sum_1099_div_qualified(documents: list[Document]) -> float:
    total = 0.0
    for d in documents:
        if d.doc_type != DocType.DIV1099.value or not d.parsed_json:
            continue
        data = json.loads(d.parsed_json)
        v = parsed_field_value(data.get("fields", {}), "qualified_dividends_1b")
        if isinstance(v, (int, float)):
            total += float(v)
    return total


def sum_fed_withheld_sources(documents: list[Document]) -> float:
    total = 0.0
    for d in documents:
        if not d.parsed_json:
            continue
        data = json.loads(d.parsed_json)
        fields = data.get("fields", {})
        if d.doc_type == DocType.W2.value:
            v = parsed_field_value(fields, "fed_withholding_box2")
        elif d.doc_type == DocType.INT1099.value:
            v = parsed_field_value(fields, "fed_withheld_box4")
        elif d.doc_type == DocType.DIV1099.value:
            v = parsed_field_value(fields, "fed_withheld_4")
        else:
            v = None
        if isinstance(v, (int, float)):
            total += float(v)
    return total


def get_return_1040_fields(documents: list[Document]) -> dict[str, float | bool | None]:
    for d in documents:
        if d.doc_type == DocType.RETURN_1040.value and d.parsed_json:
            data = json.loads(d.parsed_json)
            out: dict[str, float | bool | None] = {}
            for k, fv in data.get("fields", {}).items():
                if isinstance(fv, dict):
                    out[k] = fv.get("value")  # type: ignore[assignment]
            return out
    return {}


def sum_1099_nec_box1(documents: list[Document]) -> float:
    total = 0.0
    for d in documents:
        if d.doc_type != DocType.NEC1099.value or not d.parsed_json:
            continue
        data = json.loads(d.parsed_json)
        v = parsed_field_value(data.get("fields", {}), "nec_box1")
        if isinstance(v, (int, float)):
            total += float(v)
    return total


def sum_misc_for_schedule1_other(documents: list[Document]) -> tuple[float, bool]:
    """Sum amounts that commonly flow to Sch 1 line 8 vs Schedule E/other.

    Uses MISC box 3 (other income) when present; otherwise legacy misc_income_legacy.
    Does not include rents/royalties (boxes 1–2).
    """
    total = 0.0
    used_legacy = False
    for d in documents:
        if d.doc_type != DocType.MISC1099.value or not d.parsed_json:
            continue
        data = json.loads(d.parsed_json)
        fld = data.get("fields", {})
        v = parsed_field_value(fld, "misc_box3_other")
        if isinstance(v, (int, float)):
            total += float(v)
            continue
        leg = parsed_field_value(fld, "misc_income_legacy")
        if isinstance(leg, (int, float)):
            total += float(leg)
            used_legacy = True
    return total, used_legacy


def get_first_rsu_espp(documents: list[Document]) -> dict[str, Any] | None:
    for d in documents:
        if d.doc_type == DocType.RSU_ESPP.value and d.parsed_json:
            return json.loads(d.parsed_json)
    return None


def load_case_documents(session, case_id: str) -> list[Document]:
    stmt = select(Document).where(Document.case_id == case_id)
    return list(session.exec(stmt).all())
