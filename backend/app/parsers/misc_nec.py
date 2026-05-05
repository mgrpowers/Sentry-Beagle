from __future__ import annotations

import re

from app.models import Provenance
from app.parsers.common import parse_money
from app.parsers.results import ParsedDocument, ParsedField


def parse_1099_misc(text: str) -> ParsedDocument:
    """Extract common boxes; Schedule 1 line 8 ties mainly to NEC + MISC box 3 (Other income)."""
    t = text or ""
    snippet = lambda s: Provenance(snippet=s[:260])
    fields: dict[str, ParsedField] = {}

    # Box 3 — Other income (common match to Schedule 1 line 8 / 8z)
    for pat, key, label in (
        (
            r"(?:^|\n)\s*3\s+Other\s+(?:income|Income)[^\d]{0,80}?([\d,]+\.\d{2})",
            "misc_box3_other",
            "1099-MISC box 3 (other income)",
        ),
        (
            r"(?:Other\s+income|OTHER\s+INCOME)[^\d]{0,50}([\d,]+\.\d{2})",
            "misc_box3_other",
            "1099-MISC box 3 (other income)",
        ),
    ):
        m = re.search(pat, t, re.IGNORECASE | re.MULTILINE)
        if m and not fields.get("misc_box3_other"):
            fields["misc_box3_other"] = ParsedField(
                name=label, value=parse_money(m.group(1)), provenance=snippet(m.group(0))
            )
            break

    # Box 1 — Rents (often Schedule E, not Schedule 1 line 8)
    m1 = re.search(
        r"(?:^|\n)\s*1\s+Rents[^\d]{0,60}?([\d,]+\.\d{2})",
        t,
        re.IGNORECASE | re.MULTILINE,
    )
    if m1:
        fields["misc_box1_rents"] = ParsedField(
            name="1099-MISC box 1 (rents)", value=parse_money(m1.group(1)), provenance=snippet(m1.group(0))
        )

    # Box 2 — Royalties
    m2 = re.search(
        r"(?:^|\n)\s*2\s+Royalties?[^\d]{0,60}?([\d,]+\.\d{2})",
        t,
        re.IGNORECASE | re.MULTILINE,
    )
    if m2:
        fields["misc_box2_royalties"] = ParsedField(
            name="1099-MISC box 2 (royalties)",
            value=parse_money(m2.group(1)),
            provenance=snippet(m2.group(0)),
        )

    # Legacy single-hit (avoid duplicating box 3 if already set)
    if "misc_box3_other" not in fields:
        m = re.search(
            r"(?:rents|royalties|other\s+income|nonemployee)[^\d]{0,50}([\d,]+\.\d{2})",
            t,
            re.IGNORECASE,
        )
        if m:
            fields["misc_income_legacy"] = ParsedField(
                name="1099-MISC amount (unclassified)",
                value=parse_money(m.group(1)),
                provenance=snippet(m.group(0)),
            )

    return ParsedDocument(doc_type="1099_misc", fields=fields)


def parse_1099_nec(text: str) -> ParsedDocument:
    t = text or ""
    prov = Provenance(snippet=t[:320])
    m = re.search(
        r"(?:nonemployee\s+compensation|box\s*1)[^\d]{0,45}([\d,]+\.\d{2})",
        t,
        re.IGNORECASE,
    )
    fields: dict[str, ParsedField] = {}
    if m:
        fields["nec_box1"] = ParsedField(name="NEC box 1", value=parse_money(m.group(1)), provenance=prov)
    return ParsedDocument(doc_type="1099_nec", fields=fields)
