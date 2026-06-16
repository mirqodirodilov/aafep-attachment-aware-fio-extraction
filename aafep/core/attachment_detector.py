import re

from pydantic import BaseModel

from aafep.core.attachment_reference_parser import ParsedReference, parse_attachment_reference
from aafep.schemas.document_schema import ExtractedDocument
from aafep.utils.regex_patterns import ATTACHMENT_REFERENCE_PATTERNS
from aafep.utils.text_normalizer import normalize_for_search


class AttachmentReference(BaseModel):
    raw_text: str
    normalized_number: int
    page_num: int
    char_offset: int
    pattern_type: str = "APPENDIX"
    context_snippet: str = ""
    parsed: ParsedReference


FUZZY_ATTACHMENT_REFERENCE_PATTERNS = [
    r"\b[I1l]\s*l\s*o\s*v\s*a\s*[№#\-–—_:]*\s*(\d{1,3})\b",
    r"\b(\d{1,3})\s*[\-–—_]*\s*[I1l]\s*l\s*o\s*v\s*a\b",
    r"\b(?:[I1l]lova|lova)\s*[№#\-–—_:]*\s*(\d{1,3})\b",
    r"\b(\d{1,3})\s*[\-–—_]*\s*(?:[I1l]lova|lova)\b",
    r"\b[Pp]\s*r\s*i\s*l\s*o\s*z\s*h\s*e\s*n\s*i\s*e\s*[№#\-–—_:]*\s*(\d{1,3})\b",
]


def _get_context(text: str, start: int, end: int, window: int = 100) -> str:
    left = max(0, start - window)
    right = min(len(text), end + window)
    return text[left:right].strip()


def _unique_text_variants(text: str) -> list[str]:
    normalized = normalize_for_search(text)
    compact = re.sub(r"\s+", "", normalized)
    line_joined = re.sub(r"(?<=[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳ])\s+(?=[A-Za-zА-Яа-яЁёЎўҚқҒғҲҳ])", "", normalized)
    digit_joined = re.sub(r"(?<=\d)\s+(?=\d)", "", normalized)

    variants = [
        normalized,
        compact,
        line_joined,
        digit_joined,
    ]

    unique: list[str] = []

    for variant in variants:
        if variant and variant not in unique:
            unique.append(variant)

    return unique


def _extract_reference_matches(text: str) -> list[tuple[str, int, int, int]]:
    matches: list[tuple[str, int, int, int]] = []
    patterns = ATTACHMENT_REFERENCE_PATTERNS + FUZZY_ATTACHMENT_REFERENCE_PATTERNS

    for pattern in patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            number_text = match.group(1)

            try:
                number = int(number_text)
            except ValueError:
                continue

            raw_text = match.group(0)
            matches.append((raw_text, number, match.start(), match.end()))

    return matches


def detect_attachment_references(document: ExtractedDocument) -> list[AttachmentReference]:
    references: list[AttachmentReference] = []
    seen: set[tuple[int, int]] = set()

    for page in document.pages:
        source_text = page.normalized_text or page.raw_text or ""
        variants = _unique_text_variants(source_text)

        for variant in variants:
            extracted_matches = _extract_reference_matches(variant)

            for raw_text, number, start, end in extracted_matches:
                key = (page.page_num, number)

                if key in seen:
                    continue

                parsed = parse_attachment_reference(raw_text, number)

                references.append(
                    AttachmentReference(
                        raw_text=raw_text,
                        normalized_number=number,
                        page_num=page.page_num,
                        char_offset=start,
                        context_snippet=_get_context(variant, start, end),
                        parsed=parsed,
                    )
                )

                seen.add(key)

    return sorted(
        references,
        key=lambda item: (item.page_num, item.char_offset, item.normalized_number),
    )