from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select

from app.api.deps import get_db_session
from app.api.schemas import CaseCreate, CaseDetailOut, CaseOut, DocumentOut
from app.models import Case, Document

router = APIRouter()


@router.get("", response_model=list[CaseOut])
def list_cases(session: Session = Depends(get_db_session)):
    cases = session.exec(select(Case).order_by(Case.created_at.desc())).all()
    return [CaseOut.model_validate(c) for c in cases]


@router.post("", response_model=CaseOut)
def create_case(body: CaseCreate, session: Session = Depends(get_db_session)):
    c = Case(name=body.name, tax_year=body.tax_year)
    session.add(c)
    session.commit()
    session.refresh(c)
    return CaseOut.model_validate(c)


@router.get("/{case_id}", response_model=CaseDetailOut)
def get_case(case_id: str, session: Session = Depends(get_db_session)):
    c = session.get(Case, case_id)
    if not c:
        raise HTTPException(404, "case not found")
    docs = session.exec(select(Document).where(Document.case_id == case_id)).all()
    return CaseDetailOut(
        id=c.id,
        name=c.name,
        tax_year=c.tax_year,
        created_at=c.created_at,
        documents=[DocumentOut.model_validate(d) for d in docs],
    )


@router.delete("/{case_id}")
def delete_case(case_id: str, session: Session = Depends(get_db_session)):
    c = session.get(Case, case_id)
    if not c:
        raise HTTPException(404, "case not found")
    for d in session.exec(select(Document).where(Document.case_id == case_id)).all():
        session.delete(d)
    session.delete(c)
    session.commit()
    return {"ok": True}
