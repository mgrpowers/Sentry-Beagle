from __future__ import annotations

import enum
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field
from sqlmodel import Field as SQLField
from sqlmodel import SQLModel


class DocType(str, enum.Enum):
    UNKNOWN = "unknown"
    W2 = "w2"
    INT1099 = "1099_int"
    DIV1099 = "1099_div"
    B1099 = "1099_b"
    MISC1099 = "1099_misc"
    NEC1099 = "1099_nec"
    RSU_ESPP = "rsu_espp"
    RETURN_1040 = "return_1040"
    RETURN_STATE = "return_state"
    INFO_1095_B = "1095_b"
    BROKER_LETTER = "broker_letter"
    OTHER = "other"


class DocStatus(str, enum.Enum):
    PENDING = "pending"
    EXTRACTED = "extracted"
    PARSED = "parsed"
    FAILED = "failed"


class Case(SQLModel, table=True):
    id: str = SQLField(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    name: str = SQLField(default="Untitled case")
    tax_year: int | None = None
    created_at: datetime = SQLField(default_factory=datetime.utcnow)


class Document(SQLModel, table=True):
    id: str = SQLField(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    case_id: str = SQLField(foreign_key="case.id", index=True)
    original_filename: str
    stored_path: str
    doc_type: str = SQLField(default=DocType.UNKNOWN.value)
    status: str = SQLField(default=DocStatus.PENDING.value)
    confidence: float | None = None
    raw_text: str | None = None
    parsed_json: str | None = None
    error_message: str | None = None
    created_at: datetime = SQLField(default_factory=datetime.utcnow)


# --- Audit / reconciliation (Pydantic only) ---


class Provenance(BaseModel):
    page: int | None = None
    snippet: str | None = None


class FindingSeverity(str, enum.Enum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"


class FindingSource(str, enum.Enum):
    RULE = "rule"
    LLM = "llm"


class AuditFinding(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    code: str
    title: str
    severity: FindingSeverity
    source: FindingSource
    message: str
    expected: float | str | None = None
    actual: float | str | None = None
    delta: float | None = None
    related_doc_ids: list[str] = Field(default_factory=list)
    return_line_refs: list[str] = Field(default_factory=list)


class AuditReport(BaseModel):
    case_id: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    tolerance_dollars: float = 1.0
    findings: list[AuditFinding] = Field(default_factory=list)
    case_snapshot: dict[str, Any] = Field(default_factory=dict)
