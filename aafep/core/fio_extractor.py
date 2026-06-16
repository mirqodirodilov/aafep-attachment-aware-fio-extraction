import re
from typing import Optional

from aafep.schemas.document_schema import ExtractedDocument, ExtractedPage
from aafep.schemas.fio_schema import (
    ExtractionMethod,
    FIOCandidate,
    FIOFormatType,
    LanguageType,
    ScriptType,
)
from aafep.utils.regex_patterns import (
    FIO_FULL_CYRILLIC_PATTERN,
    FIO_FULL_LATIN_PATTERN,
    FIO_INITIALS_CYRILLIC_PATTERN,
    FIO_INITIALS_LATIN_PATTERN,
    FIO_LABELS,
)
from aafep.utils.text_normalizer import (
    detect_script,
    normalize_fio,
    normalize_for_search,
)


BAD_FIO_WORDS = {
    "MCHJ",
    "OOO",
    "ООО",
    "AJ",
    "АО",
    "BANK",
    "БАНК",
    "SUD",
    "СУД",
    "DEPARTAMENT",
    "ДЕПАРТАМЕНТ",
    "TASHKILOT",
    "ТАШКИЛОТ",
    "BOSHQARMA",
    "БОШҚАРМА",
    "RESPUBLIKA",
    "РЕСПУБЛИКА",
    "VILOYAT",
    "ВИЛОЯТ",
    "TUMAN",
    "ТУМАН",
    "PDF",
    "AAFEP",
    "MAIN",
    "ATTACHMENT",
    "TEST",
    "OCR",
    "FILE",
    "HUJJAT",
    "ILOVA",
    "MAVJUD",
    "MA'LUMOT",
    "MALUMOT",
    "MATNLI",
    "KERAK",
    "EMAS",
    "DOCUMENT",
    "DOC",
    "ФАЙЛ",
    "ТЕСТ",
}


STOP_MARKERS = [
    "Tugilgan sana",
    "Tug'ilgan sana",
    "Tug‘ilgan sana",
    "Tugilgan",
    "Tug'ilgan",
    "Tug‘ilgan",
    "Lavozim",
    "Lavozimi",
    "Manzil",
    "Telefon",
    "Sana",
    "File",
    "Hujjat",
    "Ilova",
    "Qo'shimcha",
    "Qo‘shimcha",
    "Mavjud",
    "Bu",
    "File:",
    "Должность",
    "Должности",
    "Адрес",
    "Дата",
    "Телефон",
    "Файл",
]


def _detect_language_by_text(text: str) -> LanguageType:
    lowered = text.lower()

    if any(token in lowered for token in ["ответчик", "истец", "заявитель", "ф.и.о", "фио"]):
        return LanguageType.RU

    script = detect_script(text)

    if script in {"CYRILLIC", "LATIN", "MIXED"}:
        return LanguageType.UZ

    return LanguageType.UNKNOWN


def _script_to_enum(value: str) -> ScriptType:
    if value == "LATIN":
        return ScriptType.LATIN
    if value == "CYRILLIC":
        return ScriptType.CYRILLIC
    if value == "MIXED":
        return ScriptType.MIXED
    return ScriptType.UNKNOWN


def _looks_like_initials(value: str) -> bool:
    latin = re.search(r"\b[A-Z][a-zA-Z'’`\-]{2,30}\s+[A-Z]\.\s*[A-Z]\.$", value)
    cyrillic = re.search(
        r"\b[А-ЯЁЎҚҒҲ][А-Яа-яЁёЎўҚқҒғҲҳ'’`\-]{2,30}\s+[А-ЯЁЎҚҒҲ]\.\s*[А-ЯЁЎҚҒҲ]\.$",
        value,
    )
    return bool(latin or cyrillic)


def _clean_candidate_text(value: str) -> str:
    value = normalize_for_search(value)
    value = value.strip(" ,:;|[](){}")
    value = re.sub(r"\s+", " ", value).strip()

    if _looks_like_initials(value):
        return value

    value = value.strip(".")

    return value.strip()


def _remove_label_from_value(value: str) -> str:
    cleaned = value

    for label in FIO_LABELS:
        cleaned = re.sub(
            rf"(?i){re.escape(label)}\s*[:\-–—]*\s*",
            "",
            cleaned,
        )

    return cleaned.strip()


def _cut_after_stop_markers(value: str) -> str:
    cleaned = value

    for marker in STOP_MARKERS:
        pattern = rf"(?i)\b{re.escape(marker)}\b\s*[:\-–—]?"
        match = re.search(pattern, cleaned)

        if match:
            cleaned = cleaned[:match.start()]
            break

    return cleaned.strip()


def _extract_fio_like_value(value: str) -> str:
    value = _clean_candidate_text(value)
    value = _remove_label_from_value(value)
    value = _cut_after_stop_markers(value)
    value = _clean_candidate_text(value)

    initial_patterns = [
        FIO_INITIALS_LATIN_PATTERN,
        FIO_INITIALS_CYRILLIC_PATTERN,
    ]

    for pattern in initial_patterns:
        match = re.search(pattern, value)

        if match:
            return _clean_candidate_text(match.group(0))

    full_patterns = [
        FIO_FULL_LATIN_PATTERN,
        FIO_FULL_CYRILLIC_PATTERN,
    ]

    for pattern in full_patterns:
        match = re.search(pattern, value)

        if match:
            return _clean_candidate_text(match.group(0))

    words = value.split()

    if len(words) >= 3:
        return _clean_candidate_text(" ".join(words[:3]))

    return value


def _is_valid_fio(value: str) -> bool:
    value = _clean_candidate_text(value)

    if not value:
        return False

    words = value.split()

    if len(words) < 2:
        return False

    if len(words) > 4:
        return False

    upper_value = normalize_fio(value)

    for bad_word in BAD_FIO_WORDS:
        if bad_word in upper_value:
            return False

    if len(re.findall(r"\d", value)) > 0:
        return False

    letter_words = [
        word for word in words
        if re.search(r"[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳ]", word)
    ]

    if len(letter_words) < 2:
        return False

    if len(words) == 2 and not _looks_like_initials(value):
        return False

    return True


def _format_type(value: str) -> FIOFormatType:
    if re.search(r"\b[A-ZА-ЯЁЎҚҒҲ]\.\s*[A-ZА-ЯЁЎҚҒҲ]\.", value):
        return FIOFormatType.INITIALS

    words = value.split()

    if len(words) >= 3:
        return FIOFormatType.FULL_NAME

    return FIOFormatType.PARTIAL


def _make_candidate(
    value: str,
    document: ExtractedDocument,
    page: ExtractedPage,
    method: ExtractionMethod,
    confidence: float,
    label_context: Optional[str] = None,
    line_num: Optional[int] = None,
) -> Optional[FIOCandidate]:
    value = _extract_fio_like_value(value)

    if not _is_valid_fio(value):
        return None

    script = _script_to_enum(detect_script(value))
    language = _detect_language_by_text(value)

    return FIOCandidate(
        raw_text=value,
        normalized=normalize_fio(value),
        script=script,
        language=language,
        format_type=_format_type(value),
        extraction_method=method,
        source_type=document.source_type.value,
        source_file=document.filename,
        attachment_number=document.declared_index,
        page_num=page.page_num,
        line_num=line_num,
        label_context=label_context,
        confidence=confidence,
    )


def _deduplicate_candidates(candidates: list[FIOCandidate]) -> list[FIOCandidate]:
    best_by_key: dict[str, FIOCandidate] = {}

    for candidate in candidates:
        key = candidate.normalized

        if key not in best_by_key:
            best_by_key[key] = candidate
            continue

        if candidate.confidence > best_by_key[key].confidence:
            best_by_key[key] = candidate

    return list(best_by_key.values())


def _line_based_label_extraction(
    document: ExtractedDocument,
    page: ExtractedPage,
) -> list[FIOCandidate]:
    candidates: list[FIOCandidate] = []

    text = page.normalized_text or page.raw_text or ""
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    labels_pattern = "|".join(re.escape(label) for label in FIO_LABELS)
    pattern = re.compile(rf"(?i)(?:{labels_pattern})\s*[:\-–—]\s*(.+)$")

    for index, line in enumerate(lines, start=1):
        match = pattern.search(line)

        if not match:
            continue

        value = match.group(1).strip()

        candidate = _make_candidate(
            value=value,
            document=document,
            page=page,
            method=ExtractionMethod.LABEL_BASED,
            confidence=0.95,
            label_context=line,
            line_num=index,
        )

        if candidate:
            candidates.append(candidate)

    return candidates


def _inline_label_extraction(
    document: ExtractedDocument,
    page: ExtractedPage,
) -> list[FIOCandidate]:
    candidates: list[FIOCandidate] = []

    text = normalize_for_search(page.normalized_text or page.raw_text or "")
    labels_pattern = "|".join(re.escape(label) for label in FIO_LABELS)

    pattern = re.compile(
        rf"(?i)(?:{labels_pattern})\s*[:\-–—]\s*"
        rf"(.{{2,160}})"
    )

    for match in pattern.finditer(text):
        value = match.group(1)

        candidate = _make_candidate(
            value=value,
            document=document,
            page=page,
            method=ExtractionMethod.LABEL_BASED,
            confidence=0.95,
            label_context=match.group(0),
            line_num=None,
        )

        if candidate:
            candidates.append(candidate)

    return candidates


def _table_header_matches(cell: str) -> bool:
    normalized = normalize_for_search(cell).lower()

    header_tokens = [
        "f.i.sh",
        "fish",
        "fio",
        "ism",
        "familiya",
        "ф.и.о",
        "фио",
        "фамилия",
        "исм",
    ]

    return any(token in normalized for token in header_tokens)


def _table_extraction(
    document: ExtractedDocument,
    page: ExtractedPage,
) -> list[FIOCandidate]:
    candidates: list[FIOCandidate] = []

    for table in page.tables:
        if not table:
            continue

        fio_columns: list[int] = []

        for row in table[:3]:
            for col_index, cell in enumerate(row):
                if cell and _table_header_matches(str(cell)):
                    fio_columns.append(col_index)

        if not fio_columns:
            continue

        for row in table[1:]:
            for col_index in fio_columns:
                if col_index >= len(row):
                    continue

                cell_value = str(row[col_index]).strip()

                candidate = _make_candidate(
                    value=cell_value,
                    document=document,
                    page=page,
                    method=ExtractionMethod.TABLE,
                    confidence=0.85,
                    label_context="TABLE_COLUMN",
                    line_num=None,
                )

                if candidate:
                    candidates.append(candidate)

    return candidates


def _regex_extraction(
    document: ExtractedDocument,
    page: ExtractedPage,
) -> list[FIOCandidate]:
    candidates: list[FIOCandidate] = []

    text = normalize_for_search(page.normalized_text or page.raw_text or "")

    regex_jobs = [
        (FIO_FULL_LATIN_PATTERN, 0.70),
        (FIO_FULL_CYRILLIC_PATTERN, 0.70),
        (FIO_INITIALS_LATIN_PATTERN, 0.60),
        (FIO_INITIALS_CYRILLIC_PATTERN, 0.60),
    ]

    for pattern, confidence in regex_jobs:
        for match in re.finditer(pattern, text):
            value = match.group(0)

            candidate = _make_candidate(
                value=value,
                document=document,
                page=page,
                method=ExtractionMethod.REGEX,
                confidence=confidence,
                label_context=None,
                line_num=None,
            )

            if candidate:
                candidates.append(candidate)

    return candidates


def extract_fio_candidates(document: ExtractedDocument) -> list[FIOCandidate]:
    candidates: list[FIOCandidate] = []

    for page in document.pages:
        candidates.extend(_line_based_label_extraction(document, page))
        candidates.extend(_inline_label_extraction(document, page))
        candidates.extend(_table_extraction(document, page))
        candidates.extend(_regex_extraction(document, page))

    deduplicated = _deduplicate_candidates(candidates)

    return sorted(
        deduplicated,
        key=lambda item: item.confidence,
        reverse=True,
    )


def extract_best_fio(document: ExtractedDocument) -> Optional[FIOCandidate]:
    candidates = extract_fio_candidates(document)

    if not candidates:
        return None

    return candidates[0]