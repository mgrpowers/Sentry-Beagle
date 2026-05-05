from __future__ import annotations

import re

from app.models import Provenance
from app.parsers.common import find_line_amount, parse_money
from app.parsers.results import ParsedDocument, ParsedField


def _prov(sn: str) -> Provenance:
    return Provenance(snippet=sn[:200])


def parse_1040_bundle(text: str) -> ParsedDocument:
    """Parse key 1040 + Schedule B lines from OCR/text."""
    t = text or ""
    fields: dict[str, ParsedField] = {}

    def add(key: str, name: str, val: float | None, sn: str):
        if val is not None:
            fields[key] = ParsedField(name=name, value=val, provenance=_prov(sn))

    # 1040 lines (year-agnostic patterns)
    # Line 1a: allow broker/W-2 wording and "box 1" digits between label and amount
    add(
        "1040_1a_wages",
        "1040 Line 1a wages",
        find_line_amount(t, r"1a\b[^\n]{0,200}?([\d,]+\.\d{2})\b"),
        t,
    )

    add(
        "1040_2b_interest",
        "1040 Line 2b taxable interest",
        find_line_amount(t, r"2b\b[^\n]{0,120}?([\d,]+\.\d{2})\b"),
        t,
    )
    add(
        "1040_3a_ordinary_div",
        "1040 Line 3a ordinary dividends",
        find_line_amount(t, r"3a\b[^\n]{0,120}?([\d,]+\.\d{2})\b"),
        t,
    )
    add(
        "1040_3b_qualified_div",
        "1040 Line 3b qualified dividends",
        find_line_amount(t, r"3b\b[^\n]{0,120}?([\d,]+\.\d{2})\b"),
        t,
    )
    add(
        "1040_7_capital_gain",
        "1040 Line 7 capital gain or loss",
        find_line_amount(t, r"7\b[^\n]{0,160}?([\d,]+\.\d{2})\b"),
        t,
    )
    add(
        "1040_25a_withholding",
        "1040 Line 25a federal income tax withheld",
        find_line_amount(t, r"25a\b[^\n]{0,200}?([\d,]+\.\d{2})\b"),
        t,
    )

    # Schedule B
    add(
        "sch_b_interest_total",
        "Schedule B Part I total interest",
        find_line_amount(t, r"4\b[^\n]{0,120}?([\d,]+\.\d{2})\b"),
        t,
    )

    # Schedule D summary
    add(
        "sch_d_16_total",
        "Schedule D line 16",
        find_line_amount(t, r"16\b[^\n]{0,120}?([\d,]+\.\d{2})\b"),
        t,
    )

    # Form 8949 adjustment codes (B = basis reported to IRS was incorrect)
    m_b = re.search(r"\b8949\b.*?\bB\b", t, re.IGNORECASE | re.DOTALL)
    if m_b:
        fields["8949_basis_adjustment_indicator"] = ParsedField(
            name="8949 basis adjustment (code B) mentioned",
            value=True,
            provenance=_prov(m_b.group(0)),
        )

    m_adj = re.search(
        r"(?:adjustment|column\s*\(?g\)?)[^\d]{0,40}([\d,]+\.\d{2})",
        t,
        re.IGNORECASE,
    )
    if m_adj:
        add("8949_adjustment_amount_guess", "Possible 8949 adjustment amount", parse_money(m_adj.group(1)), t)

    # Schedule 1 Part I — line 8 "Other income" (1099-NEC/MISC linkage)
    sch1_patterns = (
        (
            r"8\b[^\n]{0,140}?(?:Other\s+income|other\s+income)[^\n]{0,220}?([\d,]+\.\d{2})\b",
            "sch1_line_8_other_income",
            "Schedule 1 line 8 (other income)",
        ),
        (
            # Sometimes line number and label appear on consecutive wrapped lines in PDF text
            r"(?:schedule\s+1|additional\s+income|SCHEDULE\s+1)[^\n]{0,400}?8\b[^\n]{0,120}?other\s+income[^\n]{0,220}?([\d,]+\.\d{2})\b",
            "sch1_line_8_other_income",
            "Schedule 1 line 8 (other income)",
        ),
    )
    for pat, key, title in sch1_patterns:
        if fields.get(key):
            break
        v = find_line_amount(t, pat)
        if v is not None:
            add(key, title, v, t)
            break

    # Schedule C — line 31 net profit or (loss); NEC often nets here vs Schedule 1 line 8
    sch_c_pat = (
        r"31\b[^\n]{0,220}?(?:Net\s+profit|net\s+profit)\s+(?:or|and)\s+\(?loss\)?[^\n]{0,120}?([\d,]+\.\d{2})\b",
    )
    for pat in sch_c_pat:
        v = find_line_amount(t, pat)
        if v is not None:
            add("sch_c_line_31_net_profit", "Schedule C line 31 (net profit or loss)", v, t)
            break

    return ParsedDocument(doc_type="return_1040", fields=fields)
