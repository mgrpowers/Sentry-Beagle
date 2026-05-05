from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.models import Provenance


class ParsedField(BaseModel):
    name: str
    value: float | str | bool | None
    provenance: Provenance = Field(default_factory=Provenance)


class ParsedDocument(BaseModel):
    """Structured parse result stored as JSON on Document."""

    doc_type: str
    fields: dict[str, ParsedField | Any] = Field(default_factory=dict)
    supplemental_rows: list[dict[str, Any]] = Field(default_factory=list)

    def to_serializable(self) -> dict:
        out: dict = {"doc_type": self.doc_type, "fields": {}, "supplemental_rows": self.supplemental_rows}
        for k, v in self.fields.items():
            if isinstance(v, ParsedField):
                out["fields"][k] = {"name": v.name, "value": v.value, "provenance": v.provenance.model_dump()}
            else:
                out["fields"][k] = v
        return out
