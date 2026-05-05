import json
import os
from pathlib import Path

import fitz
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setenv("TAXCHECKER_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("TAXCHECKER_STRICT_OFFLINE", "0")

    from app.api.deps import get_db_session
    from app import db as db_mod
    from app.main import app
    from app.models import Case, Document

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    db_mod._engine = engine

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db_session] = override_session

    def write_pdf(path: Path, lines: list[str]):
        doc = fitz.open()
        page = doc.new_page()
        y = 72
        for line in lines:
            page.insert_text((72, y), line, fontsize=11)
            y += 14
        doc.save(path)
        doc.close()

    data_root = tmp_path / "data"
    (data_root / "cases" / "c1").mkdir(parents=True)

    w2 = data_root / "cases" / "c1" / "w2.pdf"
    write_pdf(
        w2,
        [
            "Form W-2 Wage and Tax Statement",
            "1 Wages, tips, other compensation 50,000.00",
            "2 Federal income tax withheld 8,000.00",
        ],
    )
    r1040 = data_root / "cases" / "c1" / "1040.pdf"
    write_pdf(
        r1040,
        [
            "Form 1040 U.S. Individual Income Tax Return",
            "1a Total amount from Form(s) W-2, box 1 50,000.00",
            "25a Federal income tax withheld from: Form(s) W-2 8,000.00",
        ],
    )

    with Session(engine) as s:
        s.add(Case(id="c1", name="test"))
        s.add(
            Document(
                id="d_w2",
                case_id="c1",
                original_filename="w2.pdf",
                stored_path=str(w2),
                doc_type="w2",
                status="parsed",
                parsed_json=json.dumps(
                    {
                        "doc_type": "w2",
                        "fields": {
                            "wages_box1": {"value": 50000.0},
                            "fed_withholding_box2": {"value": 8000.0},
                        },
                        "supplemental_rows": [],
                    }
                ),
            )
        )
        s.add(
            Document(
                id="d1040",
                case_id="c1",
                original_filename="1040.pdf",
                stored_path=str(r1040),
                doc_type="return_1040",
                status="parsed",
                parsed_json=json.dumps(
                    {
                        "doc_type": "return_1040",
                        "fields": {
                            "1040_1a_wages": {"value": 50000.0},
                            "1040_25a_withholding": {"value": 8000.0},
                        },
                        "supplemental_rows": [],
                    }
                ),
            )
        )
        s.commit()

    yield TestClient(app)
    app.dependency_overrides.clear()
    db_mod._engine = None


def test_audit_rule_pass(client: TestClient):
    r = client.post("/api/cases/c1/audit", params={"include_llm": "false"})
    assert r.status_code == 200
    data = r.json()
    codes = [f["code"] for f in data["report"]["findings"]]
    assert "FED_W2_1A" in codes
    w2_finding = next(f for f in data["report"]["findings"] if f["code"] == "FED_W2_1A")
    assert w2_finding["severity"] == "pass"


@pytest.fixture()
def client_nec(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setenv("TAXCHECKER_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("TAXCHECKER_STRICT_OFFLINE", "0")

    from app.api.deps import get_db_session
    from app import db as db_mod
    from app.main import app
    from app.models import Case, Document

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)
    db_mod._engine = engine

    def override_session():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db_session] = override_session

    data_root = tmp_path / "data"
    cdir = data_root / "cases" / "nec1"
    cdir.mkdir(parents=True)
    dummy_pdf = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"
    (cdir / "dummy.pdf").write_bytes(dummy_pdf)
    (cdir / "dummy2.pdf").write_bytes(dummy_pdf)

    with Session(engine) as s:
        s.add(Case(id="nec1", name="nec test"))
        s.add(
            Document(
                id="dnec",
                case_id="nec1",
                original_filename="nec.pdf",
                stored_path=str(cdir / "dummy.pdf"),
                doc_type="1099_nec",
                status="parsed",
                parsed_json=json.dumps(
                    {
                        "doc_type": "1099_nec",
                        "fields": {"nec_box1": {"value": 6200.0}},
                        "supplemental_rows": [],
                    }
                ),
            )
        )
        s.add(
            Document(
                id="dret",
                case_id="nec1",
                original_filename="1040.pdf",
                stored_path=str(cdir / "dummy2.pdf"),
                doc_type="return_1040",
                status="parsed",
                parsed_json=json.dumps(
                    {
                        "doc_type": "return_1040",
                        "fields": {
                            "sch1_line_8_other_income": {"value": 6200.0},
                            "1040_1a_wages": {"value": 0.0},
                        },
                        "supplemental_rows": [],
                    }
                ),
            )
        )
        s.commit()

    yield TestClient(app)
    app.dependency_overrides.clear()
    db_mod._engine = None


def test_audit_nec_schedule1_pass(client_nec: TestClient):
    r = client_nec.post("/api/cases/nec1/audit", params={"include_llm": "false"})
    assert r.status_code == 200
    codes = [f["code"] for f in r.json()["report"]["findings"]]
    assert "FED_NEC_SCH1_MATCH" in codes
    fmatch = next(x for x in r.json()["report"]["findings"] if x["code"] == "FED_NEC_SCH1_MATCH")
    assert fmatch["severity"] == "pass"
