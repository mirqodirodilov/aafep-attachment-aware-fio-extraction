from aafep.core.fio_extractor import extract_best_fio, extract_fio_candidates
from aafep.schemas.document_schema import ExtractedDocument, ExtractedPage, SourceType
from aafep.schemas.fio_schema import ExtractionMethod, FIOFormatType, ScriptType


def build_doc(
    text: str,
    source_type: SourceType = SourceType.ATTACHMENT,
    filename: str = "attachment.pdf",
    declared_index: int | None = 16,
    tables: list[list[list[str]]] | None = None,
) -> ExtractedDocument:
    return ExtractedDocument(
        file_id="doc",
        filename=filename,
        path=f"data/input/{filename}",
        source_type=source_type,
        declared_index=declared_index,
        pages=[
            ExtractedPage(
                page_num=1,
                raw_text=text,
                normalized_text=text,
                tables=tables or [],
            )
        ],
    )


def test_extract_latin_fio_by_fish_label():
    doc = build_doc(
        "ILOVA 16\nF.I.Sh.: Karimov Jasur Abdullayevich\nLavozim: mutaxassis"
    )

    candidate = extract_best_fio(doc)

    assert candidate is not None
    assert candidate.raw_text == "Karimov Jasur Abdullayevich"
    assert candidate.normalized == "KARIMOV JASUR ABDULLAYEVICH"
    assert candidate.extraction_method == ExtractionMethod.LABEL_BASED
    assert candidate.script == ScriptType.LATIN
    assert candidate.format_type == FIOFormatType.FULL_NAME
    assert candidate.source_type == SourceType.ATTACHMENT.value
    assert candidate.attachment_number == 16
    assert candidate.confidence == 0.95


def test_extract_latin_fio_by_ism_familiya_label():
    doc = build_doc(
        "Ism familiya: Aliyev Sardor Akmalovich"
    )

    candidate = extract_best_fio(doc)

    assert candidate is not None
    assert candidate.raw_text == "Aliyev Sardor Akmalovich"
    assert candidate.extraction_method == ExtractionMethod.LABEL_BASED


def test_extract_cyrillic_fio_by_fio_label():
    doc = build_doc(
        "Приложение 9\nФ.И.О.: Каримов Жасур Абдуллаевич"
    )

    candidate = extract_best_fio(doc)

    assert candidate is not None
    assert candidate.raw_text == "Каримов Жасур Абдуллаевич"
    assert candidate.extraction_method == ExtractionMethod.LABEL_BASED
    assert candidate.script == ScriptType.CYRILLIC
    assert candidate.format_type == FIOFormatType.FULL_NAME


def test_extract_cyrillic_fio_by_javobgar_label():
    doc = build_doc(
        "Жавобгар: Тошматов Али Абдурахмонович"
    )

    candidate = extract_best_fio(doc)

    assert candidate is not None
    assert candidate.raw_text == "Тошматов Али Абдурахмонович"
    assert candidate.extraction_method == ExtractionMethod.LABEL_BASED


def test_extract_fio_from_table_column():
    table = [
        ["№", "F.I.Sh.", "Lavozim"],
        ["1", "Karimov Jasur Abdullayevich", "Mutaxassis"],
        ["2", "Aliyev Sardor Akmalovich", "Bosh mutaxassis"],
    ]

    doc = build_doc(
        "Jadvaldagi ma'lumotlar",
        tables=[table],
    )

    candidates = extract_fio_candidates(doc)

    assert len(candidates) >= 2
    assert candidates[0].extraction_method == ExtractionMethod.TABLE
    assert candidates[0].confidence == 0.85


def test_extract_standalone_latin_fio_by_regex():
    doc = build_doc(
        "Mazkur hujjatda Karimov Jasur Abdullayevich nomzodi ko‘rsatilgan."
    )

    candidate = extract_best_fio(doc)

    assert candidate is not None
    assert candidate.raw_text == "Karimov Jasur Abdullayevich"
    assert candidate.extraction_method == ExtractionMethod.REGEX
    assert candidate.confidence == 0.70


def test_extract_standalone_cyrillic_fio_by_regex():
    doc = build_doc(
        "Мазкур ҳужжатда Каримов Жасур Абдуллаевич кўрсатилган."
    )

    candidate = extract_best_fio(doc)

    assert candidate is not None
    assert candidate.raw_text == "Каримов Жасур Абдуллаевич"
    assert candidate.extraction_method == ExtractionMethod.REGEX
    assert candidate.script == ScriptType.CYRILLIC


def test_extract_initials_latin():
    doc = build_doc(
        "Hujjatda Karimov J.A. ko‘rsatilgan."
    )

    candidate = extract_best_fio(doc)

    assert candidate is not None
    assert candidate.raw_text == "Karimov J.A."
    assert candidate.format_type == FIOFormatType.INITIALS
    assert candidate.confidence == 0.60


def test_extract_initials_cyrillic():
    doc = build_doc(
        "Ҳужжатда Каримов Ж.А. кўрсатилган."
    )

    candidate = extract_best_fio(doc)

    assert candidate is not None
    assert candidate.raw_text == "Каримов Ж.А."
    assert candidate.format_type == FIOFormatType.INITIALS
    assert candidate.script == ScriptType.CYRILLIC


def test_no_fio_returns_empty_list():
    doc = build_doc(
        "Bu hujjatda tashkilot nomi bor, lekin inson F.I.Sh. mavjud emas."
    )

    candidates = extract_fio_candidates(doc)

    assert candidates == []


def test_bad_organization_name_is_not_fio():
    doc = build_doc(
        "F.I.Sh.: Biznesni Rivojlantirish Bank"
    )

    candidates = extract_fio_candidates(doc)

    assert candidates == []


def test_label_candidate_has_higher_priority_than_regex_candidate():
    doc = build_doc(
        "Matnda Aliyev Sardor Akmalovich bor. F.I.Sh.: Karimov Jasur Abdullayevich"
    )

    candidate = extract_best_fio(doc)

    assert candidate is not None
    assert candidate.raw_text == "Karimov Jasur Abdullayevich"
    assert candidate.extraction_method == ExtractionMethod.LABEL_BASED
    assert candidate.confidence == 0.95