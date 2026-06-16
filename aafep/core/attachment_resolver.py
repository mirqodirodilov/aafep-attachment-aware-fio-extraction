import re
from enum import Enum
from typing import Optional

from pydantic import BaseModel

from aafep.core.attachment_reference_parser import ParsedReference
from aafep.schemas.document_schema import AttachmentFile, ExtractedDocument
from aafep.utils.regex_patterns import ATTACHMENT_REFERENCE_PATTERNS
from aafep.utils.text_normalizer import normalize_for_search


class AttachmentMatchMethod(str, Enum):
    METADATA = "METADATA"
    FILENAME = "FILENAME"
    HEADER = "HEADER"
    PAGE_MARKER = "PAGE_MARKER"
    FUZZY = "FUZZY"


class ResolvedAttachment(BaseModel):
    attachment_file: AttachmentFile
    extracted_document: Optional[ExtractedDocument] = None
    attachment_number: int
    match_method: AttachmentMatchMethod
    match_score: float
    matched_on: str


def _safe_int(value: object) -> Optional[int]:
    if value is None:
        return None

    try:
        if isinstance(value, int):
            return value

        text = str(value).strip()
        match = re.search(r"\d{1,3}", text)

        if not match:
            return None

        return int(match.group(0))
    except Exception:
        return None


def _extract_numbers_from_text(text: str) -> list[int]:
    numbers = []

    for match in re.finditer(r"\d{1,3}", text):
        try:
            numbers.append(int(match.group(0)))
        except ValueError:
            continue

    return numbers


def _normalize_filename(filename: str) -> str:
    name = filename.lower().strip()

    # Extension olib tashlash
    name = re.sub(r"\.(pdf|docx|doc|jpg|jpeg|png)$", "", name, flags=re.IGNORECASE)

    # Belgilarni oddiy ko‘rinishga keltirish
    name = name.replace("–", "-").replace("—", "-")
    name = re.sub(r"[\s_.,()\[\]{}]+", "-", name)
    name = re.sub(r"-+", "-", name)

    return name.strip("-")


def _metadata_number(attachment: AttachmentFile) -> Optional[int]:
    if attachment.declared_index is not None:
        return attachment.declared_index

    possible_keys = [
        "attachment_number",
        "index",
        "sequence",
        "number",
        "order",
        "ilova_number",
        "appendix_number",
        "attachment_index",
    ]

    for key in possible_keys:
        if key in attachment.metadata:
            parsed = _safe_int(attachment.metadata.get(key))
            if parsed is not None:
                return parsed

    return None


def _contains_reference_number(text: str, expected_number: int) -> Optional[str]:
    normalized_text = normalize_for_search(text)

    for pattern in ATTACHMENT_REFERENCE_PATTERNS:
        for match in re.finditer(pattern, normalized_text, flags=re.IGNORECASE):
            try:
                number = int(match.group(1))
            except Exception:
                continue

            if number == expected_number:
                return match.group(0)

    return None


def _first_page_header_text(extracted_document: ExtractedDocument, max_chars: int = 1500) -> str:
    if not extracted_document.pages:
        return ""

    first_page = extracted_document.pages[0]
    text = first_page.normalized_text or first_page.raw_text or ""

    # Header sifatida 1-sahifaning bosh qismini olamiz
    return text[:max_chars]


def _all_pages_text(extracted_document: ExtractedDocument) -> str:
    chunks = []

    for page in extracted_document.pages:
        text = page.normalized_text or page.raw_text or ""
        if text:
            chunks.append(text)

    return "\n".join(chunks)


def _roman_to_int(value: str) -> Optional[int]:
    roman_map = {
        "I": 1,
        "II": 2,
        "III": 3,
        "IV": 4,
        "V": 5,
        "VI": 6,
        "VII": 7,
        "VIII": 8,
        "IX": 9,
        "X": 10,
        "XI": 11,
        "XII": 12,
        "XIII": 13,
        "XIV": 14,
        "XV": 15,
        "XVI": 16,
        "XVII": 17,
        "XVIII": 18,
        "XIX": 19,
        "XX": 20,
        "XXI": 21,
        "XXII": 22,
        "XXIII": 23,
        "XXIV": 24,
        "XXV": 25,
        "XXVI": 26,
        "XXVII": 27,
        "XXVIII": 28,
        "XXIX": 29,
        "XXX": 30,
    }

    return roman_map.get(value.upper().strip())


def _contains_roman_reference(text: str, expected_number: int) -> Optional[str]:
    normalized = normalize_for_search(text)

    patterns = [
        r"\b(?:Ilova|ILOVA|ilova)\s*[№#\-–—_:]*\s*([IVXLCDM]{1,10})\b",
        r"\b(?:Илова|ИЛОВА|илова)\s*[№#\-–—_:]*\s*([IVXLCDM]{1,10})\b",
        r"\b(?:Приложение|приложение|Прил\.?|прил\.?)\s*[№#\-–—_:]*\s*([IVXLCDM]{1,10})\b",
    ]

    for pattern in patterns:
        for match in re.finditer(pattern, normalized, flags=re.IGNORECASE):
            roman = match.group(1)
            number = _roman_to_int(roman)

            if number == expected_number:
                return match.group(0)

    return None


def _match_by_metadata(
    reference: ParsedReference,
    attachments: list[AttachmentFile],
    extracted_attachments: dict[str, ExtractedDocument],
) -> Optional[ResolvedAttachment]:
    for attachment in attachments:
        number = _metadata_number(attachment)

        if number == reference.attachment_number:
            return ResolvedAttachment(
                attachment_file=attachment,
                extracted_document=extracted_attachments.get(attachment.file_id),
                attachment_number=reference.attachment_number,
                match_method=AttachmentMatchMethod.METADATA,
                match_score=1.0,
                matched_on=f"metadata/decalared_index={number}",
            )

    return None


def _match_by_filename(
    reference: ParsedReference,
    attachments: list[AttachmentFile],
    extracted_attachments: dict[str, ExtractedDocument],
) -> Optional[ResolvedAttachment]:
    expected = reference.attachment_number

    for attachment in attachments:
        normalized_filename = _normalize_filename(attachment.filename)
        numbers = _extract_numbers_from_text(normalized_filename)

        if expected in numbers:
            return ResolvedAttachment(
                attachment_file=attachment,
                extracted_document=extracted_attachments.get(attachment.file_id),
                attachment_number=expected,
                match_method=AttachmentMatchMethod.FILENAME,
                match_score=0.85,
                matched_on=f"filename={attachment.filename}",
            )

    return None


def _match_by_header(
    reference: ParsedReference,
    attachments: list[AttachmentFile],
    extracted_attachments: dict[str, ExtractedDocument],
) -> Optional[ResolvedAttachment]:
    expected = reference.attachment_number

    for attachment in attachments:
        extracted = extracted_attachments.get(attachment.file_id)

        if not extracted:
            continue

        header_text = _first_page_header_text(extracted)
        matched_text = _contains_reference_number(header_text, expected)

        if matched_text:
            return ResolvedAttachment(
                attachment_file=attachment,
                extracted_document=extracted,
                attachment_number=expected,
                match_method=AttachmentMatchMethod.HEADER,
                match_score=0.80,
                matched_on=matched_text,
            )

    return None


def _match_by_page_marker(
    reference: ParsedReference,
    attachments: list[AttachmentFile],
    extracted_attachments: dict[str, ExtractedDocument],
) -> Optional[ResolvedAttachment]:
    expected = reference.attachment_number

    for attachment in attachments:
        extracted = extracted_attachments.get(attachment.file_id)

        if not extracted:
            continue

        all_text = _all_pages_text(extracted)
        matched_text = _contains_reference_number(all_text, expected)

        if matched_text:
            return ResolvedAttachment(
                attachment_file=attachment,
                extracted_document=extracted,
                attachment_number=expected,
                match_method=AttachmentMatchMethod.PAGE_MARKER,
                match_score=0.70,
                matched_on=matched_text,
            )

    return None


def _match_by_fuzzy(
    reference: ParsedReference,
    attachments: list[AttachmentFile],
    extracted_attachments: dict[str, ExtractedDocument],
) -> Optional[ResolvedAttachment]:
    expected = reference.attachment_number

    # Roman raqamlar yoki noaniq yozuvlar uchun fallback
    for attachment in attachments:
        extracted = extracted_attachments.get(attachment.file_id)

        if not extracted:
            continue

        header_text = _first_page_header_text(extracted)
        matched_roman = _contains_roman_reference(header_text, expected)

        if matched_roman:
            return ResolvedAttachment(
                attachment_file=attachment,
                extracted_document=extracted,
                attachment_number=expected,
                match_method=AttachmentMatchMethod.FUZZY,
                match_score=0.50,
                matched_on=matched_roman,
            )

        all_text = _all_pages_text(extracted)
        matched_roman = _contains_roman_reference(all_text, expected)

        if matched_roman:
            return ResolvedAttachment(
                attachment_file=attachment,
                extracted_document=extracted,
                attachment_number=expected,
                match_method=AttachmentMatchMethod.FUZZY,
                match_score=0.50,
                matched_on=matched_roman,
            )

    return None


def resolve_attachment(
    reference: ParsedReference,
    attachments: list[AttachmentFile],
    extracted_attachments: dict[str, ExtractedDocument],
    min_score: float = 0.40,
) -> Optional[ResolvedAttachment]:
    """
    ParsedReference, masalan "Ilova-16" -> attachment_number=16,
    real attachment fayl bilan bog‘lanadi.

    Priority:
    1. Metadata match
    2. Filename match
    3. Header match
    4. Page marker match
    5. Fuzzy / Roman number match

    Agar hech narsa topilmasa None qaytaradi.
    """

    if not attachments:
        return None

    strategies = [
        _match_by_metadata,
        _match_by_filename,
        _match_by_header,
        _match_by_page_marker,
        _match_by_fuzzy,
    ]

    for strategy in strategies:
        result = strategy(reference, attachments, extracted_attachments)

        if result and result.match_score >= min_score:
            return result

    return None