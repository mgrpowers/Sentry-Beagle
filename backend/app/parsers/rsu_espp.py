from __future__ import annotations

import re

from app.models import Provenance
from app.parsers.common import parse_money
from app.parsers.results import ParsedDocument, ParsedField


def parse_rsu_espp(text: str) -> ParsedDocument:
    """Employer / broker equity supplement: capture basis adjustment hints."""
    t = text or ""
    fields: dict[str, ParsedField] = {}

    patterns = [
        (r"adjusted\s+cost\s+basis[^\d]{0,40}([\d,]+\.\d{2})", "adjusted_cost_basis"),
        (r"supplemental\s+information[^\d]{0,120}([\d,]+\.\d{2})", "supplemental_amount"),
        (r"per\s+share\s+value[^\d]{0,30}([\d,]+\.\d{2})", "per_share_value"),
        (r"grant\s+date\s+fmv[^\d]{0,30}([\d,]+\.\d{2})", "grant_fmv"),
    ]
    for pat, key in patterns:
        m = re.search(pat, t, re.IGNORECASE)
        if m:
            val = parse_money(m.group(1))
            if val is not None:
                fields[key] = ParsedField(
                    name=key.replace("_", " ").title(),
                    value=val,
                    provenance=Provenance(snippet=m.group(0)[:200]),
                )

    # Broker name hints
    for name in ("FIDELITY", "SCHWAB", "ETRADE", "E*TRADE", "MORGAN STANLEY"):
        if name in t.upper():
            fields["broker_hint"] = ParsedField(
                name="Broker hint", value=name, provenance=Provenance(snippet=t[:120])
            )
            break

    return ParsedDocument(doc_type="rsu_espp", fields=fields)
