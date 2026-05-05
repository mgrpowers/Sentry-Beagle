"""Low-structure IRS / broker documents (often no numeric tie-out to Form 1040)."""

from __future__ import annotations

import re

from app.models import Provenance
from app.parsers.results import ParsedDocument, ParsedField


def parse_1095_b(text: str) -> ParsedDocument:
    """Form 1095-B — proof of minimum essential coverage; retain for ACA records."""
    t = text or ""
    fields: dict[str, ParsedField] = {}
    m = re.search(r"(Issuer|Insurance\s+company|employer\s+sponsor)[^\n]{0,120}?(\w[^\n]{2,80})", t[:2000], re.I)
    if m:
        fields["issuer_hint"] = ParsedField(
            name="Issuer hint", value=m.group(2).strip(), provenance=Provenance(snippet=m.group(0)[:160])
        )
    return ParsedDocument(doc_type="1095_b", fields=fields)


def parse_broker_letter(text: str) -> ParsedDocument:
    """Cover / summary letters (e.g. E*TRADE) — cross-check against consolidated 1099 PDFs."""
    t = (text or "")[:4000]
    fields: dict[str, ParsedField] = {}
    for label, pat in (
        ("account_hint", r"(?:account|Acct\.?)\s*(?:#|number|ending)\s*[:#]?\s*([*\d\w\-]{4,25})"),
        ("tax_year_hint", r"(?:tax\s+year|fiscal|for\s+the\s+year)\s*[:#]?\s*(20\d{2})"),
    ):
        m = re.search(pat, t, re.I)
        if m:
            fields[label] = ParsedField(
                name=label.replace("_", " ").title(),
                value=m.group(1).strip(),
                provenance=Provenance(snippet=m.group(0)[:120]),
            )
    return ParsedDocument(doc_type="broker_letter", fields=fields)
