from __future__ import annotations

import re

from app.models import Provenance
from app.parsers.common import parse_money
from app.parsers.results import ParsedDocument, ParsedField


def parse_1099_b(text: str) -> ParsedDocument:
    """Extract summary lines and per-lot rows where possible."""
    t = text or ""

    rows: list[dict] = []
    # Short-term proceeds/cost basis summary lines (broker-specific wording varies)
    for kind, pat in (
        (
            "st",
            r"(?:short[- ]term|short\s+term)[^\d]{0,80}proceeds[^\d]{0,40}([\d,]+\.\d{2})",
        ),
        ("st", r"Totals\s+for\s+short[- ]term[^\d]{0,60}([\d,]+\.\d{2})"),
    ):
        m = re.search(pat, t, re.IGNORECASE)
        if m:
            rows.append({"term": "short", "field": "proceeds", "amount": parse_money(m.group(1))})
            break
    for kind, pat in (
        ("lt", r"(?:long[- ]term|long\s+term)[^\d]{0,80}proceeds[^\d]{0,40}([\d,]+\.\d{2})"),
        ("lt", r"Totals\s+for\s+long[- ]term[^\d]{0,60}([\d,]+\.\d{2})"),
    ):
        m = re.search(pat, t, re.IGNORECASE)
        if m:
            rows.append({"term": "long", "field": "proceeds", "amount": parse_money(m.group(1))})
            break

    # Proceeds / cost basis table-ish lines: "Description ... 1,234.56 ... 1,100.00"
    lot_pat = re.compile(
        r"^(.{5,60}?)\s+([\d,]+\.\d{2})\s+([\d,]+\.\d{2})\s*$",
        re.MULTILINE,
    )
    for m in lot_pat.finditer(t):
        desc, p, c = m.group(1).strip(), parse_money(m.group(2)), parse_money(m.group(3))
        if p and c and p > 0 and c >= 0:
            rows.append({"description": desc, "proceeds": p, "cost_basis": c})

    fields: dict[str, ParsedField] = {}
    # Aggregate if we found lots
    total_p = sum(r.get("proceeds") or 0 for r in rows if "proceeds" in r and isinstance(r.get("proceeds"), (int, float)))
    total_c = sum(
        r.get("cost_basis") or 0 for r in rows if "cost_basis" in r and isinstance(r.get("cost_basis"), (int, float))
    )
    if total_p:
        fields["aggregate_proceeds"] = ParsedField(
            name="Aggregate proceeds (parsed)",
            value=total_p,
            provenance=Provenance(snippet=t[:400]),
        )
    if total_c:
        fields["aggregate_cost_basis"] = ParsedField(
            name="Aggregate cost basis (parsed)",
            value=total_c,
            provenance=Provenance(snippet=t[:400]),
        )

    return ParsedDocument(doc_type="1099_b", fields=fields, supplemental_rows=rows[:500])
