from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation


def parse_money(s: str | None) -> float | None:
    if s is None:
        return None
    t = str(s).strip()
    if not t:
        return None
    neg = False
    if t.startswith("(") and t.endswith(")"):
        neg = True
        t = t[1:-1]
    t = t.replace("$", "").replace(",", "").strip()
    try:
        v = float(Decimal(t))
        return -v if neg else v
    except (InvalidOperation, ValueError):
        return None


def find_box_amount(text: str, box_label: str | re.Pattern[str]) -> float | None:
    """Find a dollar amount near a box label (W-2 / 1099 style)."""
    if isinstance(box_label, str):
        pat = re.compile(
            rf"{re.escape(box_label)}[\s:.\-]*\$?\s*([\(\-]?\d[\d,]*\.\d{{2}}\)?)",
            re.IGNORECASE | re.MULTILINE,
        )
    else:
        pat = box_label
    m = pat.search(text)
    if not m:
        return None
    return parse_money(m.group(1))


def find_line_amount(text: str, line_pattern: str) -> float | None:
    """Match '1a ... 12,345.67' style lines on 1040."""
    pat = re.compile(line_pattern, re.IGNORECASE | re.MULTILINE)
    m = pat.search(text)
    if not m:
        return None
    return parse_money(m.group(1))
