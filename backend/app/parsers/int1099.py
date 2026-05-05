from __future__ import annotations

import re

from app.models import Provenance
from app.parsers.common import parse_money
from app.parsers.results import ParsedDocument, ParsedField


def parse_1099_int(text: str) -> ParsedDocument:
    t = text or ""
    prov = Provenance(snippet=t[:320])

    def box1():
        m = re.search(r"interest\s+income[^\d]{0,30}([\d,]+\.\d{2})", t, re.IGNORECASE)
        if m:
            return parse_money(m.group(1))
        m2 = re.search(r"1\s+Interest\s+income[^\d]{0,20}([\d,]+\.\d{2})", t, re.IGNORECASE)
        if m2:
            return parse_money(m2.group(1))
        return None

    def box4():
        m = re.search(r"4\s+Federal\s+income\s+tax\s+withheld[^\d]{0,20}([\d,]+\.\d{2})", t, re.IGNORECASE)
        if m:
            return parse_money(m.group(1))
        return None

    fields: dict[str, ParsedField] = {}
    b1, b4 = box1(), box4()
    if b1 is not None:
        fields["interest_box1"] = ParsedField(name="Interest (box 1)", value=b1, provenance=prov)
    if b4 is not None:
        fields["fed_withheld_box4"] = ParsedField(name="Fed withheld (box 4)", value=b4, provenance=prov)
    return ParsedDocument(doc_type="1099_int", fields=fields)
