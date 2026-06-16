from aafep.core.attachment_reference_parser import parse_attachment_reference
from aafep.core.attachment_resolver import (
    AttachmentMatchMethod,
    resolve_attachment,
)
from aafep.schemas.document_schema import (
    AttachmentFile,
    ExtractedDocument,
    ExtractedPage,
    SourceType,
)


def make_attachment(
    file_id: str,
    filename: str,
    declared_index: int | None = None,
    metadata: dict | None = None,
) -> AttachmentFile:
    return AttachmentFile(
        file_id=file_id,
        path=f"data/input/{filename}",
        filename=filename,
        declared_index=declared_index,
        metadata=metadata or {},
    )


def make_extracted_attachment(
    file_id: str,
    filename: str,
    text: str,
    page_num: int = 1,
    declared_index: int | None = None,
) -> ExtractedDocument:
    return ExtractedDocument(
        file_id=file_id,
        filename=filename,
        path=f"data/input/{filename}",
        source_type=SourceType.ATTACHMENT,
        declared_index=declared_index,
        pages=[
            ExtractedPage(
                page_num=page_num,
                raw_text=text,
                normalized_text=text,
            )
        ],
    )


def test_resolve_by_declared_index_metadata():
    reference = parse_attachment_reference("Ilova-16", 16)

    attachments = [
        make_attachment("att_1", "random.pdf", declared_index=1),
        make_attachment("att_16", "namuna.pdf", declared_index=16),
    ]

    extracted = {
        "att_1": make_extracted_attachment("att_1", "random.pdf", "Ilova 1"),
        "att_16": make_extracted_attachment("att_16", "namuna.pdf", "Oddiy text"),
    }

    result = resolve_attachment(reference, attachments, extracted)

    assert result is not None
    assert result.attachment_file.file_id == "att_16"
    assert result.match_method == AttachmentMatchMethod.METADATA
    assert result.match_score == 1.0


def test_resolve_by_metadata_dict_index():
    reference = parse_attachment_reference("Ilova-7", 7)

    attachments = [
        make_attachment("att_7", "unknown_name.pdf", metadata={"index": "7"}),
    ]

    extracted = {
        "att_7": make_extracted_attachment("att_7", "unknown_name.pdf", "Some text"),
    }

    result = resolve_attachment(reference, attachments, extracted)

    assert result is not None
    assert result.attachment_file.file_id == "att_7"
    assert result.match_method == AttachmentMatchMethod.METADATA


def test_resolve_by_filename_ilova_16():
    reference = parse_attachment_reference("Ilova-16", 16)

    attachments = [
        make_attachment("att_1", "ilova-1.pdf"),
        make_attachment("att_16", "ilova-16.pdf"),
    ]

    extracted = {
        "att_1": make_extracted_attachment("att_1", "ilova-1.pdf", "Ilova 1 text"),
        "att_16": make_extracted_attachment("att_16", "ilova-16.pdf", "Ilova 16 text"),
    }

    result = resolve_attachment(reference, attachments, extracted)

    assert result is not None
    assert result.attachment_file.file_id == "att_16"
    assert result.match_method == AttachmentMatchMethod.FILENAME
    assert result.match_score == 0.85


def test_resolve_by_filename_dynamic_number_25():
    reference = parse_attachment_reference("Приложение 25", 25)

    attachments = [
        make_attachment("att_5", "attachment_5.pdf"),
        make_attachment("att_25", "attachment_025_final.pdf"),
    ]

    extracted = {
        "att_5": make_extracted_attachment("att_5", "attachment_5.pdf", "Attachment 5"),
        "att_25": make_extracted_attachment("att_25", "attachment_025_final.pdf", "Attachment 25"),
    }

    result = resolve_attachment(reference, attachments, extracted)

    assert result is not None
    assert result.attachment_file.file_id == "att_25"
    assert result.match_method == AttachmentMatchMethod.FILENAME


def test_resolve_by_header_when_filename_has_no_number():
    reference = parse_attachment_reference("Ilova-16", 16)

    attachments = [
        make_attachment("att_x", "namuna.pdf"),
    ]

    extracted = {
        "att_x": make_extracted_attachment(
            "att_x",
            "namuna.pdf",
            "ILOVA 16\nF.I.Sh.: Karimov Jasur Abdullayevich",
        ),
    }

    result = resolve_attachment(reference, attachments, extracted)

    assert result is not None
    assert result.attachment_file.file_id == "att_x"
    assert result.match_method == AttachmentMatchMethod.HEADER
    assert result.match_score == 0.80


def test_resolve_by_page_marker_when_header_does_not_have_reference():
    reference = parse_attachment_reference("Приложение 9", 9)

    attachments = [
        make_attachment("att_9", "namuna.pdf"),
    ]

    extracted = {
        "att_9": ExtractedDocument(
            file_id="att_9",
            filename="namuna.pdf",
            path="data/input/namuna.pdf",
            source_type=SourceType.ATTACHMENT,
            pages=[
                ExtractedPage(
                    page_num=1,
                    raw_text="Bu birinchi sahifa. Bu yerda ilova raqami yo‘q.",
                    normalized_text="Bu birinchi sahifa. Bu yerda ilova raqami yo‘q.",
                ),
                ExtractedPage(
                    page_num=2,
                    raw_text="Приложение 9\nФ.И.О.: Каримов Жасур Абдуллаевич",
                    normalized_text="Приложение 9\nФ.И.О.: Каримов Жасур Абдуллаевич",
                ),
            ],
        )
    }

    result = resolve_attachment(reference, attachments, extracted)

    assert result is not None
    assert result.attachment_file.file_id == "att_9"
    assert result.match_method == AttachmentMatchMethod.PAGE_MARKER
    assert result.match_score == 0.70


def test_resolve_by_roman_number_fuzzy():
    reference = parse_attachment_reference("Ilova-16", 16)

    attachments = [
        make_attachment("att_xvi", "namuna.pdf"),
    ]

    extracted = {
        "att_xvi": make_extracted_attachment(
            "att_xvi",
            "namuna.pdf",
            "ILOVA XVI\nF.I.Sh.: Karimov Jasur Abdullayevich",
        ),
    }

    result = resolve_attachment(reference, attachments, extracted)

    assert result is not None
    assert result.attachment_file.file_id == "att_xvi"
    assert result.match_method == AttachmentMatchMethod.FUZZY
    assert result.match_score == 0.50


def test_resolve_returns_none_when_no_attachments():
    reference = parse_attachment_reference("Ilova-16", 16)

    result = resolve_attachment(reference, [], {})

    assert result is None


def test_resolve_returns_none_when_no_match_found():
    reference = parse_attachment_reference("Ilova-99", 99)

    attachments = [
        make_attachment("att_1", "ilova-1.pdf"),
        make_attachment("att_2", "ilova-2.pdf"),
    ]

    extracted = {
        "att_1": make_extracted_attachment("att_1", "ilova-1.pdf", "Ilova 1"),
        "att_2": make_extracted_attachment("att_2", "ilova-2.pdf", "Ilova 2"),
    }

    result = resolve_attachment(reference, attachments, extracted)

    assert result is None