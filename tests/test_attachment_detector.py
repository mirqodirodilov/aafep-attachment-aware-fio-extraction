import pytest

from aafep.core.attachment_detector import detect_attachment_references
from aafep.schemas.document_schema import ExtractedDocument, ExtractedPage, SourceType


def build_main_doc(text: str) -> ExtractedDocument:
    return ExtractedDocument(
        file_id="main",
        filename="main.pdf",
        path="main.pdf",
        source_type=SourceType.MAIN_DOC,
        pages=[
            ExtractedPage(
                page_num=1,
                raw_text=text,
                normalized_text=text,
            )
        ],
    )


@pytest.mark.parametrize(
    "text, expected_number",
    [
        ("Ma'lumotlar Ilova-1 da keltirilgan.", 1),
        ("Ma'lumotlar Ilova 2 da keltirilgan.", 2),
        ("Ma'lumotlar Ilova №3 da keltirilgan.", 3),
        ("Ma'lumotlar 4-ilova da keltirilgan.", 4),
        ("Ma'lumotlar ILOVA-16 da keltirilgan.", 16),
        ("Ma'lumotlar Илова-25 da keltirilgan.", 25),
        ("Ma'lumotlar Приложение 7 da keltirilgan.", 7),
        ("Ma'lumotlar Прил. 8 da keltirilgan.", 8),
        ("Ma'lumotlar Appendix 9 da keltirilgan.", 9),
        ("Ma'lumotlar Attachment 99 da keltirilgan.", 99),
    ],
)
def test_detect_dynamic_attachment_reference_numbers(text, expected_number):
    doc = build_main_doc(text)

    refs = detect_attachment_references(doc)

    assert len(refs) == 1
    assert refs[0].normalized_number == expected_number


def test_detect_multiple_attachment_references_in_one_document():
    doc = build_main_doc(
        "Ushbu hujjat bo‘yicha ma'lumotlar Ilova-2, Ilova-5 va Приложение 9 da ko‘rsatilgan."
    )

    refs = detect_attachment_references(doc)
    numbers = sorted([ref.normalized_number for ref in refs])

    assert numbers == [2, 5, 9]


def test_no_attachment_reference_returns_empty_list():
    doc = build_main_doc(
        "Ushbu hujjatda hech qanday ilova havolasi mavjud emas."
    )

    refs = detect_attachment_references(doc)

    assert refs == []