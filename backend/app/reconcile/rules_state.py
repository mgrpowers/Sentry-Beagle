from __future__ import annotations

import json

from app.config import settings
from app.models import AuditFinding, DocType, Document, FindingSeverity, FindingSource


def state_rule_findings(documents: list[Document]) -> list[AuditFinding]:
    """Pluggable state checks; default CA compares parsed state wages to sum W-2 if both exist."""
    code = settings.default_state_code.upper()
    findings: list[AuditFinding] = []

    state_doc = next((d for d in documents if d.doc_type == DocType.RETURN_STATE.value and d.parsed_json), None)
    if not state_doc:
        return findings

    data = json.loads(state_doc.parsed_json)
    fields = data.get("fields", {})
    ca_wages = None
    if code == "CA":
        w = fields.get("ca_540_wages", {})
        if isinstance(w, dict):
            ca_wages = w.get("value")

    if code == "CA" and isinstance(ca_wages, (int, float)):
        from app.reconcile.snapshot import sum_w2_wages

        sw = sum_w2_wages(documents)
        if sw > 0:
            tol = 1.0
            delta = float(sw) - float(ca_wages)
            sev = FindingSeverity.PASS if abs(delta) <= tol else FindingSeverity.WARN
            findings.append(
                AuditFinding(
                    code="CA_WAGES_12",
                    title="CA Form 540 line 12 vs W-2 wages",
                    severity=sev,
                    source=FindingSource.RULE,
                    message=f"Sum W-2 box1 {sw:,.2f} vs CA 540 line 12 {float(ca_wages):,.2f}.",
                    expected=sw,
                    actual=float(ca_wages),
                    delta=delta,
                    related_doc_ids=[state_doc.id],
                    return_line_refs=["CA-540:12"],
                )
            )
    return findings
