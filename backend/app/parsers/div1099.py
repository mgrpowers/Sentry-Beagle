from __future__ import annotations

import re

from app.models import Provenance
from app.parsers.common import parse_money
from app.parsers.results import ParsedDocument, ParsedField


def parse_1099_div(text: str) -> ParsedDocument:
    t = text or ""
    prov = Provenance(snippet=t[:320])

    def find_after(label: str) -> float | None:
        m = re.search(rf"{label}[^\d]{{0,40}}([\d,]+\.\d{{2}})", t, re.IGNORECASE)
        return parse_money(m.group(1)) if m else None

    fields: dict[str, ParsedField] = {}
    # Common boxes: 1a total ordinary, 1b qualified
    a = find_after(r"1a\s+Total\s+ordinary\s+dividends")
    if a is None:
        a = find_after(r"Total\s+ordinary\s+dividends")
    b = find_after(r"1b\s+Qualified\s+dividends")
    if b is None:
        b = find_after(r"Qualified\s+dividends")
    w = find_after(r"4\s+Federal\s+income\s+tax\s+withheld")
    if a is not None:
        fields["ordinary_dividends_1a"] = ParsedField(name="Ordinary dividends (1a)", value=a, provenance=prov)
    if b is not None:
        fields["qualified_dividends_1b"] = ParsedField(name="Qualified dividends (1b)", value=b, provenance=prov)
    if w is not None:
        fields["fed_withheld_4"] = ParsedField(name="Fed withheld (4)", value=w, provenance=prov)
    return ParsedDocument(doc_type="1099_div", fields=fields)
