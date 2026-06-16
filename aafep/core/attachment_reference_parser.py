from enum import Enum
from typing import Optional

from pydantic import BaseModel

from aafep.utils.text_normalizer import detect_script


class ReferenceLanguage(str, Enum):
    UZ_LATIN = "UZ_LATIN"
    UZ_CYRILLIC = "UZ_CYRILLIC"
    RU = "RU"
    EN = "EN"
    UNKNOWN = "UNKNOWN"


class ParsedReference(BaseModel):
    attachment_number: int
    reference_type: str = "APPENDIX"
    language: ReferenceLanguage = ReferenceLanguage.UNKNOWN
    confidence: float = 0.0
    original_text: str


def detect_reference_language(raw_text: str) -> ReferenceLanguage:
    lowered = raw_text.lower()

    if "прил" in lowered or "прилож" in lowered:
        return ReferenceLanguage.RU

    if "appendix" in lowered or "attachment" in lowered or "app" in lowered:
        return ReferenceLanguage.EN

    script = detect_script(raw_text)

    if script == "CYRILLIC":
        return ReferenceLanguage.UZ_CYRILLIC

    if script == "LATIN":
        return ReferenceLanguage.UZ_LATIN

    return ReferenceLanguage.UNKNOWN


def parse_attachment_reference(raw_text: str, number: int) -> ParsedReference:
    language = detect_reference_language(raw_text)

    confidence = 0.9
    lowered = raw_text.lower()

    if "№" in raw_text:
        confidence += 0.03

    if any(keyword in lowered for keyword in ["ilova", "илова", "приложение", "appendix", "attachment"]):
        confidence += 0.05

    confidence = min(confidence, 1.0)

    return ParsedReference(
        attachment_number=number,
        language=language,
        confidence=confidence,
        original_text=raw_text,
    )