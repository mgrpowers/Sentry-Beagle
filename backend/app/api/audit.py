from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session

from app.api.deps import get_db_session, get_ollama
from app.api.schemas import AuditRunResponse
from app.llm.ollama import OllamaClient
from app.llm.second_opinion import add_llm_second_opinion
from app.models import Case
from app.reconcile.engine import run_reconciliation

router = APIRouter()


@router.post("/{case_id}/audit", response_model=AuditRunResponse)
async def run_audit(
    case_id: str,
    include_llm: bool = Query(default=True),
    session: Session = Depends(get_db_session),
    ollama: OllamaClient | None = Depends(get_ollama),
):
    c = session.get(Case, case_id)
    if not c:
        raise HTTPException(404, "case not found")
    report = run_reconciliation(session, case_id)
    if include_llm:
        if ollama is not None:
            report = await add_llm_second_opinion(ollama, report)
        else:
            from app.models import AuditFinding, FindingSeverity, FindingSource

            report.findings.append(
                AuditFinding(
                    code="LLM_SKIPPED",
                    title="Second opinion skipped",
                    severity=FindingSeverity.WARN,
                    source=FindingSource.LLM,
                    message="Ollama client unavailable; rule-based findings only.",
                )
            )
    return AuditRunResponse(report=report)
