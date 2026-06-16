from pathlib import Path

import fitz
import pytest

from aafep.core.pdf_text_extractor import (
    PDFExtractionError,
    count_total_pages,
    extract_attachment_pdf,
    extract_main_pdf,
    extract_many_attachments,
)
from aafep.schemas.document_schema import AttachmentFile, PDFFile, SourceType


def create_pdf(path: Path, pages: list[str]) -> None:
    doc = fitz.open()

    for text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), text)

    doc.save(str(path))
    doc.close()


def test_extract_main_pdf_text(tmp_path):
    pdf_path = tmp_path / "main.pdf"

    create_pdf(
        pdf_path,
        [
            "Asosiy hujjat. Ma'lumotlar Ilova-16 da keltirilgan.",
        ],
    )

    file = PDFFile(
        file_id="main",
        path=str(pdf_path),
        filename="main.pdf",
    )

    extracted = extract_main_pdf(file)

    assert extracted.file_id == "main"
    assert extracted.filename == "main.pdf"
    assert extracted.source_type == SourceType.MAIN_DOC
    assert len(extracted.pages) == 1
    assert "Ilova-16" in extracted.pages[0].raw_text
    assert extracted.ocr_used is False


def test_extract_attachment_pdf_text(tmp_path):
    pdf_path = tmp_path / "ilova-16.pdf"

    create_pdf(
        pdf_path,
        [
            "ILOVA 16\nF.I.Sh.: Karimov Jasur Abdullayevich",
        ],
    )

    file = AttachmentFile(
        file_id="att_16",
        path=str(pdf_path),
        filename="ilova-16.pdf",
        declared_index=16,
    )

    extracted = extract_attachment_pdf(file)

    assert extracted.file_id == "att_16"
    assert extracted.source_type == SourceType.ATTACHMENT
    assert extracted.declared_index == 16
    assert len(extracted.pages) == 1
    assert "Karimov Jasur" in extracted.pages[0].raw_text


def test_extract_multi_page_pdf(tmp_path):
    pdf_path = tmp_path / "multi.pdf"

    create_pdf(
        pdf_path,
        [
            "Birinchi sahifa. Ilova-2.",
            "Ikkinchi sahifa. F.I.Sh.: Aliyev Sardor Akmalovich",
        ],
    )

    file = PDFFile(
        file_id="main",
        path=str(pdf_path),
        filename="multi.pdf",
    )

    extracted = extract_main_pdf(file)

    assert len(extracted.pages) == 2
    assert extracted.pages[0].page_num == 1
    assert extracted.pages[1].page_num == 2
    assert "Aliyev Sardor" in extracted.pages[1].raw_text


def test_extract_many_attachments(tmp_path):
    pdf_1 = tmp_path / "ilova-1.pdf"
    pdf_2 = tmp_path / "ilova-2.pdf"

    create_pdf(pdf_1, ["ILOVA 1\nF.I.Sh.: Karimov Jasur Abdullayevich"])
    create_pdf(pdf_2, ["ILOVA 2\nF.I.Sh.: Aliyev Sardor Akmalovich"])

    files = [
        AttachmentFile(
            file_id="att_1",
            path=str(pdf_1),
            filename="ilova-1.pdf",
            declared_index=1,
        ),
        AttachmentFile(
            file_id="att_2",
            path=str(pdf_2),
            filename="ilova-2.pdf",
            declared_index=2,
        ),
    ]

    extracted = extract_many_attachments(files)

    assert len(extracted) == 2
    assert "att_1" in extracted
    assert "att_2" in extracted
    assert extracted["att_1"].declared_index == 1
    assert extracted["att_2"].declared_index == 2


def test_count_total_pages(tmp_path):
    pdf_1 = tmp_path / "main.pdf"
    pdf_2 = tmp_path / "att.pdf"

    create_pdf(pdf_1, ["Page 1", "Page 2"])
    create_pdf(pdf_2, ["Page 1"])

    main_file = PDFFile(
        file_id="main",
        path=str(pdf_1),
        filename="main.pdf",
    )

    att_file = AttachmentFile(
        file_id="att",
        path=str(pdf_2),
        filename="att.pdf",
        declared_index=1,
    )

    main_doc = extract_main_pdf(main_file)
    att_doc = extract_attachment_pdf(att_file)

    assert count_total_pages([main_doc, att_doc]) == 3


def test_missing_pdf_raises_error(tmp_path):
    missing_path = tmp_path / "missing.pdf"

    file = PDFFile(
        file_id="missing",
        path=str(missing_path),
        filename="missing.pdf",
    )

    with pytest.raises(PDFExtractionError):
        extract_main_pdf(file)