import json
from pathlib import Path

import fitz

from app.ingest.extract import extract_from_pdf
from app.models import DocType
from app.parsers.dispatch import parse_document_text


def _write_pdf(path: Path, lines: list[str]) -> None:
    doc = fitz.open()
    page = doc.new_page()
    y = 72
    for line in lines:
        page.insert_text((72, y), line, fontsize=11)
        y += 16
    doc.save(path)
    doc.close()


def test_extract_and_parse_w2(tmp_path: Path):
    p = tmp_path / "w2.pdf"
    _write_pdf(
        p,
        [
            "Form W-2 Wage and Tax Statement",
            "1 Wages, tips, other compensation 50,000.00",
            "2 Federal income tax withheld 8,000.00",
            "3 Social security wages 50,000.00",
            "4 Social security tax withheld 3,100.00",
            "5 Medicare wages and tips 50,000.00",
            "6 Medicare tax withheld 725.00",
        ],
    )
    text, conf = extract_from_pdf(p)
    assert conf > 0.2
    parsed = parse_document_text(DocType.W2, text)
    assert parsed.doc_type == "w2"
    wages = parsed.fields.get("wages_box1")
    assert wages is not None
    assert float(wages.value) == 50000.0


def test_parse_1040(tmp_path: Path):
    p = tmp_path / "1040.pdf"
    _write_pdf(
        p,
        [
            "Form 1040 U.S. Individual Income Tax Return",
            "1a Total amount from Form(s) W-2, box 1 50,000.00",
            "2b Taxable interest 12.00",
            "3a Ordinary dividends 100.00",
            "3b Qualified dividends 80.00",
            "25a Federal income tax withheld from: Form(s) W-2 8,000.00",
        ],
    )
    text, _ = extract_from_pdf(p)
    parsed = parse_document_text(DocType.RETURN_1040, text)
    data = json.loads(json.dumps(parsed.to_serializable()))
    f = data["fields"]
    assert f["1040_1a_wages"]["value"] == 50000.0
