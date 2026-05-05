from __future__ import annotations

import json

from app.config import settings
from app.models import AuditFinding, DocType, Document, FindingSeverity, FindingSource
from app.reconcile.snapshot import (
    get_first_rsu_espp,
    get_return_1040_fields,
    parsed_field_value,
    sum_1099_div_ordinary,
    sum_1099_div_qualified,
    sum_1099_int_interest,
    sum_1099_nec_box1,
    sum_fed_withheld_sources,
    sum_misc_for_schedule1_other,
    sum_w2_wages,
)


def _close(a: float | None, b: float | None, tol: float) -> bool:
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= tol


def _near(a: float, b: float | None, band: float) -> bool:
    if b is None:
        return False
    return abs(float(a) - float(b)) <= band


def federal_rule_findings(documents: list[Document]) -> list[AuditFinding]:
    tol = settings.reconcile_tolerance_dollars
    ret = get_return_1040_fields(documents)
    findings: list[AuditFinding] = []

    def add(
        code: str,
        title: str,
        sev: FindingSeverity,
        msg: str,
        expected=None,
        actual=None,
        delta: float | None = None,
        doc_ids: list[str] | None = None,
        lines: list[str] | None = None,
    ):
        findings.append(
            AuditFinding(
                code=code,
                title=title,
                severity=sev,
                source=FindingSource.RULE,
                message=msg,
                expected=expected,
                actual=actual,
                delta=delta,
                related_doc_ids=doc_ids or [],
                return_line_refs=lines or [],
            )
        )

    # W-2 wages vs 1040 1a
    sum_wages = sum_w2_wages(documents)
    r1a = ret.get("1040_1a_wages")
    if r1a is not None and sum_wages > 0:
        if _close(sum_wages, float(r1a), tol):
            add(
                "FED_W2_1A",
                "W-2 wages vs 1040 line 1a",
                FindingSeverity.PASS,
                f"Sum W-2 box 1 ({sum_wages:,.2f}) matches 1040 line 1a ({float(r1a):,.2f}).",
                expected=sum_wages,
                actual=float(r1a),
                delta=float(sum_wages) - float(r1a),
                lines=["1040:1a"],
            )
        else:
            add(
                "FED_W2_1A",
                "W-2 wages vs 1040 line 1a",
                FindingSeverity.FAIL,
                f"W-2 box 1 total {sum_wages:,.2f} differs from 1040 line 1a {float(r1a):,.2f}.",
                expected=sum_wages,
                actual=float(r1a),
                delta=float(sum_wages) - float(r1a),
                lines=["1040:1a"],
            )

    # Interest
    sum_int = sum_1099_int_interest(documents)
    r2b = ret.get("1040_2b_interest")
    if r2b is not None and sum_int > 0:
        sev = FindingSeverity.PASS if _close(sum_int, float(r2b), tol) else FindingSeverity.WARN
        add(
            "FED_INT_2B",
            "1099-INT vs 1040 line 2b",
            sev,
            f"1099-INT box1 total {sum_int:,.2f}; 1040 line 2b {float(r2b):,.2f}.",
            sum_int,
            float(r2b),
            float(sum_int) - float(r2b),
            lines=["1040:2b"],
        )

    # Dividends 3a / 3b
    ord_div = sum_1099_div_ordinary(documents)
    qual_div = sum_1099_div_qualified(documents)
    r3a = ret.get("1040_3a_ordinary_div")
    r3b = ret.get("1040_3b_qualified_div")
    if r3a is not None and ord_div > 0:
        sev = FindingSeverity.PASS if _close(ord_div, float(r3a), tol) else FindingSeverity.WARN
        add(
            "FED_DIV_3A",
            "1099-DIV ordinary vs 1040 line 3a",
            sev,
            f"1099-DIV 1a total {ord_div:,.2f}; 1040 line 3a {float(r3a):,.2f}.",
            ord_div,
            float(r3a),
            float(ord_div) - float(r3a),
            lines=["1040:3a"],
        )
    if r3b is not None and qual_div > 0:
        sev = FindingSeverity.PASS if _close(qual_div, float(r3b), tol) else FindingSeverity.WARN
        add(
            "FED_DIV_3B",
            "1099-DIV qualified vs 1040 line 3b",
            sev,
            f"1099-DIV 1b total {qual_div:,.2f}; 1040 line 3b {float(r3b):,.2f}.",
            qual_div,
            float(r3b),
            float(qual_div) - float(r3b),
            lines=["1040:3b"],
        )

    # Withholding 25a
    wh = sum_fed_withheld_sources(documents)
    r25 = ret.get("1040_25a_withholding")
    if r25 is not None and wh > 0:
        sev = FindingSeverity.PASS if _close(wh, float(r25), tol) else FindingSeverity.WARN
        add(
            "FED_WH_25A",
            "Withholding vs 1040 line 25a",
            sev,
            f"W-2/1099 fed withholding total {wh:,.2f}; 1040 line 25a {float(r25):,.2f}.",
            wh,
            float(r25),
            float(wh) - float(r25),
            lines=["1040:25a"],
        )

    # W-2 SS sanity (2024 wage cap placeholder — user can adjust year later)
    SS_CAP = 168600.0
    RATE_SS = 0.062
    RATE_MED = 0.0145
    for d in documents:
        if d.doc_type != DocType.W2.value or not d.parsed_json:
            continue
        data = json.loads(d.parsed_json)
        f = data.get("fields", {})
        b3 = parsed_field_value(f, "ss_wages_box3")
        b4 = parsed_field_value(f, "ss_tax_box4")
        b5 = parsed_field_value(f, "medicare_wages_box5")
        b6 = parsed_field_value(f, "medicare_tax_box6")
        if isinstance(b3, (int, float)) and isinstance(b4, (int, float)):
            exp = RATE_SS * min(float(b3), SS_CAP)
            if abs(float(b4) - exp) > max(2.0, tol):
                add(
                    "FED_W2_SS_SANITY",
                    "W-2 Social Security tax sanity",
                    FindingSeverity.WARN,
                    f"Box 4 ({float(b4):,.2f}) differs from expected ~6.2% of min(box3, cap) (~{exp:,.2f}).",
                    exp,
                    float(b4),
                    float(b4) - exp,
                    doc_ids=[d.id],
                )
        if isinstance(b5, (int, float)) and isinstance(b6, (int, float)):
            exp_m = RATE_MED * float(b5)
            if abs(float(b6) - exp_m) > max(2.0, tol):
                add(
                    "FED_W2_MED_SANITY",
                    "W-2 Medicare tax sanity",
                    FindingSeverity.WARN,
                    f"Box 6 ({float(b6):,.2f}) differs from expected 1.45% of box 5 (~{exp_m:,.2f}).",
                    exp_m,
                    float(b6),
                    float(b6) - exp_m,
                    doc_ids=[d.id],
                )

    # RSU / ESPP vs 8949 indicator
    rsu = get_first_rsu_espp(documents)
    if rsu:
        has_basis_adj = bool(ret.get("8949_basis_adjustment_indicator"))
        broker_basis = None
        for k in ("adjusted_cost_basis", "supplemental_amount"):
            v = rsu.get("fields", {}).get(k, {})
            if isinstance(v, dict) and isinstance(v.get("value"), (int, float)):
                broker_basis = float(v["value"])
                break
        if broker_basis and not has_basis_adj:
            add(
                "FED_RSU_8949",
                "Equity supplement vs Form 8949 basis adjustment",
                FindingSeverity.WARN,
                "RSU/ESPP supplement suggests a basis adjustment but no Form 8949 code B indicator was parsed "
                "from the return text. Verify Form 8949 columns (f)/(g) with your broker supplement.",
                expected="8949 code B present",
                actual="not detected in return extract",
                doc_ids=[d.id for d in documents if d.doc_type == DocType.RSU_ESPP.value][:3],
                lines=["8949"],
            )

    # 1099-NEC/MISC vs Schedule 1 line 8 and/or Schedule C line 31
    nec_misc = [d for d in documents if d.doc_type in (DocType.NEC1099.value, DocType.MISC1099.value)]
    if not nec_misc:
        return findings

    nec_sum = sum_1099_nec_box1(documents)
    misc_sch1_component, misc_used_legacy = sum_misc_for_schedule1_other(documents)
    misc_has_rents_royalties = False
    for d in nec_misc:
        if d.doc_type != DocType.MISC1099.value or not d.parsed_json:
            continue
        fld = json.loads(d.parsed_json).get("fields", {})
        if parsed_field_value(fld, "misc_box1_rents") is not None or parsed_field_value(
            fld, "misc_box2_royalties"
        ) is not None:
            misc_has_rents_royalties = True

    sourced = nec_sum + misc_sch1_component

    sch1_8 = ret.get("sch1_line_8_other_income")
    sch_c_31 = ret.get("sch_c_line_31_net_profit")

    doc_ids_nm = [d.id for d in nec_misc]

    if misc_has_rents_royalties:
        add(
            "FED_MISC_RENT_ROYALTY_NOTE",
            "1099-MISC rents or royalties detected",
            FindingSeverity.WARN,
            "This case includes 1099-MISC rents and/or royalties (typically Schedule E, not Schedule 1 line 8). "
            "Those amounts are excluded from the Sch 1 line 8 reconciliation total.",
            doc_ids=doc_ids_nm,
            lines=["Schedule E"],
        )

    if sourced <= 0:
        add(
            "FED_NEC_MISC_PARSE",
            "1099-NEC/MISC could not compute amounts",
            FindingSeverity.WARN,
            "1099-NEC or 1099-MISC uploads were classified but no dollar amounts were parsed. "
                "Improve PDF quality or verify extract text.",
            doc_ids=doc_ids_nm,
            lines=["Schedule 1:8", "Schedule C"],
        )
        return findings

    tol_m = max(tol, 1.0)
    lineage_note = ""
    if misc_used_legacy:
        lineage_note = " Includes unclassified 1099-MISC line (legacy parse); verify not rent/royalty. "

    def _explain_total() -> str:
        return (
            f"1099-NEC box 1 total ${nec_sum:,.2f} plus MISC amounts counted as Schedule 1 other income "
            f"${misc_sch1_component:,.2f} => ${sourced:,.2f}.{lineage_note}".strip()
        )

    sch_c_band = tol_m * 75.0  # broader: net profit rarely equals NEC dollar-for-dollar

    if sch1_8 is not None and isinstance(sch1_8, (int, float)):
        if _close(sourced, float(sch1_8), tol_m):
            add(
                "FED_NEC_SCH1_MATCH",
                "1099-NEC/MISC vs Schedule 1 line 8",
                FindingSeverity.PASS,
                (
                    _explain_total()
                    + f" Matches Schedule 1 line 8 ({float(sch1_8):,.2f}) within ${tol_m:g}."
                ),
                sourced,
                float(sch1_8),
                float(sourced) - float(sch1_8),
                doc_ids=doc_ids_nm,
                lines=["Schedule 1:8"],
            )
        elif sch_c_31 is not None and isinstance(sch_c_31, (int, float)) and (
            _near(sourced, float(sch_c_31), sch_c_band)
            and not _close(sourced, float(sch1_8), tol_m * 10)
        ):
            add(
                "FED_NEC_SCHC_MATCH",
                "1099-NEC/MISC vs Schedule C (alternate)",
                FindingSeverity.WARN,
                (
                    _explain_total()
                    + (
                        f" Does not match Schedule 1 line 8 ({float(sch1_8):,.2f}), but is near "
                        f"Schedule C line 31 ({float(sch_c_31):,.2f}) within ${sch_c_band:g}. NEC often flows to "
                        "Schedule C; verify the correct placement."
                    )
                ),
                sourced,
                float(sch_c_31),
                float(sourced) - float(sch_c_31),
                doc_ids=doc_ids_nm,
                lines=["Schedule 1:8", "Schedule C:31"],
            )
        else:
            add(
                "FED_NEC_SCH1_MISMATCH",
                "1099-NEC/MISC vs Schedule 1 line 8",
                FindingSeverity.FAIL,
                _explain_total()
                + (
                    f" Differs from Schedule 1 line 8 ({float(sch1_8):,.2f}); delta ${float(sourced) - float(sch1_8):,.2f}. "
                    "If amounts were reported on Schedule C net profit instead, review Schedule C."
                ),
                sourced,
                float(sch1_8),
                float(sourced) - float(sch1_8),
                doc_ids=doc_ids_nm,
                lines=["Schedule 1:8", "Schedule C"],
            )
    elif sch_c_31 is not None and isinstance(sch_c_31, (int, float)) and _near(
        sourced, float(sch_c_31), sch_c_band
    ):
        add(
            "FED_NEC_SCHC_MATCH",
            "1099-NEC/MISC vs Schedule C line 31",
            FindingSeverity.PASS,
            (
                _explain_total()
                + (
                    " No Schedule 1 line 8 parsed from the return; total is near Schedule C "
                    f"line 31 ({float(sch_c_31):,.2f}) within broader tolerance (${sch_c_band:g})."
                )
            ),
            sourced,
            float(sch_c_31),
            float(sourced) - float(sch_c_31),
            doc_ids=doc_ids_nm,
            lines=["Schedule C:31"],
        )
    else:
        add(
            "FED_NEC_SCH1_NEED_RETURN_LINES",
            "1099-NEC/MISC vs return (needs Schedule 1 / Schedule C lines)",
            FindingSeverity.WARN,
            (
                f"Parsed 1099-NEC/MISC source total≈ ${sourced:,.2f} ({lineage_note or ' '}Could not parse "
                "Schedule 1 line 8 or Schedule C line 31 from the filed return text. Upload a return PDF "
                "that includes those lines (or OCR) so this check can complete."
            ),
            sourced,
            sch1_8,
            None,
            doc_ids=doc_ids_nm,
            lines=["Schedule 1:8", "Schedule C:31"],
        )

    return findings
