from __future__ import annotations

from sqlmodel import Session

from app.config import settings
from app.models import AuditReport
from app.reconcile.rules_federal import federal_rule_findings
from app.reconcile.rules_state import state_rule_findings
from app.reconcile.snapshot import build_case_snapshot, load_case_documents


def run_reconciliation(session: Session, case_id: str) -> AuditReport:
    docs = load_case_documents(session, case_id)
    snapshot = build_case_snapshot(docs)
    findings = []
    findings.extend(federal_rule_findings(docs))
    findings.extend(state_rule_findings(docs))
    return AuditReport(
        case_id=case_id,
        tolerance_dollars=settings.reconcile_tolerance_dollars,
        findings=findings,
        case_snapshot=snapshot,
    )
