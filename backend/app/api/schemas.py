from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import AuditFinding, AuditReport


class CaseCreate(BaseModel):
    name: str = "New case"
    tax_year: int | None = None


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    tax_year: int | None
    created_at: datetime


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    original_filename: str
    doc_type: str
    status: str
    confidence: float | None
    error_message: str | None


class CaseDetailOut(CaseOut):
    documents: list[DocumentOut]


class AuditRunResponse(BaseModel):
    report: AuditReport


class FindingDetailOut(AuditFinding):
    pass
