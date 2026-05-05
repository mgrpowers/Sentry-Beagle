from __future__ import annotations

from app.models import DocType
from app.parsers.b1099 import parse_1099_b
from app.parsers.div1099 import parse_1099_div
from app.parsers.int1099 import parse_1099_int
from app.parsers.misc_nec import parse_1099_misc, parse_1099_nec
from app.parsers.results import ParsedDocument
from app.parsers.info_documents import parse_1095_b, parse_broker_letter
from app.parsers.return_federal import parse_1040_bundle
from app.parsers.return_state import parse_state_return
from app.parsers.rsu_espp import parse_rsu_espp
from app.parsers.w2 import parse_w2


def parse_document_text(doc_type: DocType, text: str) -> ParsedDocument:
    match doc_type:
        case DocType.W2:
            return parse_w2(text)
        case DocType.INT1099:
            return parse_1099_int(text)
        case DocType.DIV1099:
            return parse_1099_div(text)
        case DocType.B1099:
            return parse_1099_b(text)
        case DocType.MISC1099:
            return parse_1099_misc(text)
        case DocType.NEC1099:
            return parse_1099_nec(text)
        case DocType.RSU_ESPP:
            return parse_rsu_espp(text)
        case DocType.RETURN_1040:
            return parse_1040_bundle(text)
        case DocType.RETURN_STATE:
            return parse_state_return(text)
        case DocType.INFO_1095_B:
            return parse_1095_b(text)
        case DocType.BROKER_LETTER:
            return parse_broker_letter(text)
        case _:
            return ParsedDocument(doc_type=doc_type.value, fields={})
