from pathlib import Path

import fitz

from aafep.core.pipeline import run_pipeline
from aafep.schemas.document_schema import AttachmentFile, DocumentPackage, PDFFile
from aafep.schemas.result_schema import PipelineStatus, SourceResultType


def get_test_font_file() -> str | None:
    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/calibri.ttf"),
        Path("C:/Windows/Fonts/times.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/Library/Fonts/Arial Unicode.ttf"),
    ]

    for candidate in candidates:
        if candidate.exists():
            return str(candidate)

    return None


def create_pdf(path: Path, pages: list[str]) -> None:
    doc = fitz.open()
    font_file = get_test_font_file()

    for text in pages:
        page = doc.new_page()

        if font_file:
            page.insert_font(fontname="TestFont", fontfile=font_file)
            page.insert_text((72, 72), text, fontsize=11, fontname="TestFont")
        else:
            page.insert_text((72, 72), text, fontsize=11)

    doc.save(str(path))
    doc.close()


def make_package(
    tmp_path: Path,
    main_text: str,
    attachments: list[dict],
    task_id: str = "TASK-001",
) -> DocumentPackage:
    main_path = tmp_path / "main.pdf"
    create_pdf(main_path, [main_text])

    main_pdf = PDFFile(
        file_id="main",
        path=str(main_path),
        filename="main.pdf",
    )

    attachment_files = []

    for index, attachment in enumerate(attachments, start=1):
        filename = attachment["filename"]
        text = attachment["text"]
        declared_index = attachment.get("declared_index")
        metadata = attachment.get("metadata", {})

        path = tmp_path / filename
        create_pdf(path, [text])

        attachment_files.append(
            AttachmentFile(
                file_id=f"att_{index}",
                path=str(path),
                filename=filename,
                declared_index=declared_index,
                metadata=metadata,
            )
        )

    return DocumentPackage(
        task_id=task_id,
        main_pdf=main_pdf,
        attachments=attachment_files,
    )


def test_pipeline_referenced_attachment_by_metadata(tmp_path):
    package = make_package(
        tmp_path=tmp_path,
        main_text="Asosiy hujjatda F.I.Sh. yo‘q. Ma'lumotlar Ilova-16 da keltirilgan.",
        attachments=[
            {
                "filename": "namuna.pdf",
                "declared_index": 16,
                "text": "ILOVA 16\nF.I.Sh.: Karimov Jasur Abdullayevich",
            }
        ],
    )

    result = run_pipeline(package)

    assert result.status == PipelineStatus.SUCCESS
    assert result.source_type == SourceResultType.REFERENCED_ATTACHMENT
    assert result.fio is not None
    assert result.fio.raw_text == "Karimov Jasur Abdullayevich"
    assert result.resolver.reference_found is True
    assert result.resolver.attachment_number == 16
    assert result.resolver.match_method == "METADATA"
    assert result.flags.fallback_used is False
    assert result.processing_meta["attachments_checked"] == 1


def test_pipeline_referenced_attachment_by_filename(tmp_path):
    package = make_package(
        tmp_path=tmp_path,
        main_text="Asosiy hujjat. Batafsil ma'lumot Приложение 9 da berilgan.",
        attachments=[
            {
                "filename": "attachment_9.pdf",
                "text": "Приложение 9\nФ.И.О.: Каримов Жасур Абдуллаевич",
            }
        ],
    )

    result = run_pipeline(package)

    assert result.status == PipelineStatus.SUCCESS
    assert result.source_type == SourceResultType.REFERENCED_ATTACHMENT
    assert result.fio is not None
    assert result.fio.raw_text == "Каримов Жасур Абдуллаевич"
    assert result.resolver.attachment_number == 9
    assert result.resolver.match_method == "FILENAME"


def test_pipeline_referenced_attachment_by_header_when_filename_unknown(tmp_path):
    package = make_package(
        tmp_path=tmp_path,
        main_text="Asosiy hujjatda kerakli ma'lumot Ilova-25 orqali berilgan.",
        attachments=[
            {
                "filename": "unknown_name.pdf",
                "text": "ILOVA 25\nF.I.Sh.: Aliyev Sardor Akmalovich",
            }
        ],
    )

    result = run_pipeline(package)

    assert result.status == PipelineStatus.SUCCESS
    assert result.source_type == SourceResultType.REFERENCED_ATTACHMENT
    assert result.fio is not None
    assert result.fio.raw_text == "Aliyev Sardor Akmalovich"
    assert result.resolver.match_method == "HEADER"


def test_pipeline_returns_main_doc_when_no_reference_and_main_has_fio(tmp_path):
    package = make_package(
        tmp_path=tmp_path,
        main_text="Asosiy hujjat. F.I.Sh.: Karimov Jasur Abdullayevich",
        attachments=[],
    )

    result = run_pipeline(package)

    assert result.status == PipelineStatus.SUCCESS
    assert result.source_type == SourceResultType.MAIN_DOC
    assert result.fio is not None
    assert result.fio.raw_text == "Karimov Jasur Abdullayevich"
    assert result.flags.fallback_used is False


def test_pipeline_fallback_all_attachments_when_no_reference(tmp_path):
    package = make_package(
        tmp_path=tmp_path,
        main_text="Asosiy hujjatda ilova havolasi yo‘q va F.I.Sh. ham yo‘q.",
        attachments=[
            {
                "filename": "random.pdf",
                "text": "F.I.Sh.: Karimov Jasur Abdullayevich",
            }
        ],
    )

    result = run_pipeline(package)

    assert result.status == PipelineStatus.SUCCESS
    assert result.source_type == SourceResultType.ALL_ATTACHMENTS_SCAN
    assert result.fio is not None
    assert result.fio.raw_text == "Karimov Jasur Abdullayevich"
    assert result.flags.fallback_used is True


def test_pipeline_not_found_when_no_fio_anywhere(tmp_path):
    package = make_package(
        tmp_path=tmp_path,
        main_text="Asosiy hujjatda faqat umumiy matn bor.",
        attachments=[
            {
                "filename": "empty_attachment.pdf",
                "text": "Bu ilovada ham shaxs F.I.Sh. mavjud emas.",
            }
        ],
    )

    result = run_pipeline(package)

    assert result.status == PipelineStatus.NOT_FOUND
    assert result.source_type == SourceResultType.NOT_FOUND
    assert result.fio is None
    assert result.flags.needs_human_review is True


def test_pipeline_referenced_attachment_priority_over_main_doc(tmp_path):
    package = make_package(
        tmp_path=tmp_path,
        main_text="F.I.Sh.: Aliyev Sardor Akmalovich\nQo‘shimcha ma'lumot Ilova-16 da.",
        attachments=[
            {
                "filename": "ilova-16.pdf",
                "text": "ILOVA 16\nF.I.Sh.: Karimov Jasur Abdullayevich",
            }
        ],
    )

    result = run_pipeline(package)

    assert result.status == PipelineStatus.SUCCESS
    assert result.source_type == SourceResultType.REFERENCED_ATTACHMENT
    assert result.fio is not None
    assert result.fio.raw_text == "Karimov Jasur Abdullayevich"
    assert result.resolver.attachment_number == 16


def test_pipeline_audit_trail_is_filled(tmp_path):
    package = make_package(
        tmp_path=tmp_path,
        main_text="Asosiy hujjat. Ilova-16 ga qarang.",
        attachments=[
            {
                "filename": "ilova-16.pdf",
                "text": "ILOVA 16\nF.I.Sh.: Karimov Jasur Abdullayevich",
            }
        ],
    )

    result = run_pipeline(package)

    steps = [item.step for item in result.audit_trail]

    assert "MAIN_PDF_EXTRACTED" in steps
    assert "ATTACHMENTS_EXTRACTED" in steps
    assert "ATTACHMENT_REFERENCES_DETECTED" in steps
    assert "ATTACHMENT_RESOLVE" in steps
    assert "REFERENCED_ATTACHMENT_FIO_SEARCH" in steps
    assert "CANDIDATE_RANKED" in steps