from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from sqlmodel import Session

from app.api.deps import get_db_session
from app.api.schemas import DocumentOut
from app.models import Case, DocStatus, Document
from app.services.pipeline import process_document
from app.store import save_upload

router = APIRouter()


@router.post("/{case_id}/documents", response_model=DocumentOut)
async def upload_document(
    case_id: str,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_db_session),
    file: UploadFile = File(...),
):
    if not session.get(Case, case_id):
        raise HTTPException(404, "case not found")
    content = await file.read()
    path = save_upload(case_id, file.filename or "upload.bin", content)
    doc = Document(
        case_id=case_id,
        original_filename=file.filename or path.name,
        stored_path=str(path),
        status=DocStatus.PENDING.value,
    )
    session.add(doc)
    session.commit()
    session.refresh(doc)
    background_tasks.add_task(process_document, doc.id)
    return DocumentOut.model_validate(doc)
