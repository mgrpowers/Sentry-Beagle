from __future__ import annotations

import re

from app.config import settings
from app.models import Provenance
from app.parsers.common import find_line_amount
from app.parsers.results import ParsedDocument, ParsedField


def parse_state_return(text: str, state_code: str | None = None) -> ParsedDocument:
    code = (state_code or settings.default_state_code).upper()
    t = text or ""
    fields: dict[str, ParsedField] = {}

    def add(key: str, name: str, val: float | None, sn: str):
        if val is not None:
            fields[key] = ParsedField(name=name, value=val, provenance=Provenance(snippet=sn[:200]))

    if code == "CA":
        add(
            "ca_540_wages",
            "CA Form 540 Line 12 state wages",
            find_line_amount(t, r"12\s+State\s+wages[^\d]{0,60}([\d,]+\.\d{2})"),
            t,
        )
        add(
            "ca_540_taxable_income",
            "CA Form 540 taxable income",
            find_line_amount(t, r"19\s+Taxable\s+income[^\d]{0,60}([\d,]+\.\d{2})"),
            t,
        )

    return ParsedDocument(doc_type=f"return_state_{code}", fields=fields)
