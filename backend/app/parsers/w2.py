from __future__ import annotations

import re

from app.models import Provenance
from app.parsers.common import find_box_amount, parse_money
from app.parsers.results import ParsedDocument, ParsedField


def parse_w2(text: str) -> ParsedDocument:
    t = text or ""

    def pv(snippet: str) -> Provenance:
        return Provenance(page=None, snippet=snippet[:220])

    def box1():
        m = re.search(
            r"(?:wages|wages,\s*tips)[^\d]{0,40}([\d,]+\.\d{2})",
            t,
            re.IGNORECASE,
        )
        if m:
            return parse_money(m.group(1))
        return find_box_amount(t, r"1\.?\s*Wages")

    def box2():
        return find_box_amount(t, r"2\.?\s*Federal income tax withheld")

    def box3():
        return find_box_amount(t, r"3\.?\s*Social security wages")

    def box4():
        return find_box_amount(t, r"4\.?\s*Social security tax withheld")

    def box5():
        return find_box_amount(t, r"5\.?\s*Medicare wages")

    def box6():
        return find_box_amount(t, r"6\.?\s*Medicare tax withheld")

    fields: dict[str, ParsedField] = {}
    v1, v2, v3, v4, v5, v6 = box1(), box2(), box3(), box4(), box5(), box6()
    sn = t[:600]
    if v1 is not None:
        fields["wages_box1"] = ParsedField(name="Wages (box 1)", value=v1, provenance=pv(sn))
    if v2 is not None:
        fields["fed_withholding_box2"] = ParsedField(
            name="Federal withholding (box 2)", value=v2, provenance=pv(sn)
        )
    if v3 is not None:
        fields["ss_wages_box3"] = ParsedField(name="SS wages (box 3)", value=v3, provenance=pv(sn))
    if v4 is not None:
        fields["ss_tax_box4"] = ParsedField(name="SS tax (box 4)", value=v4, provenance=pv(sn))
    if v5 is not None:
        fields["medicare_wages_box5"] = ParsedField(name="Medicare wages (box 5)", value=v5, provenance=pv(sn))
    if v6 is not None:
        fields["medicare_tax_box6"] = ParsedField(name="Medicare tax (box 6)", value=v6, provenance=pv(sn))

    return ParsedDocument(doc_type="w2", fields=fields)
