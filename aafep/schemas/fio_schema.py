from enum import Enum
from typing import Optional

from pydantic import BaseModel


class ScriptType(str, Enum):
    LATIN = "LATIN"
    CYRILLIC = "CYRILLIC"
    MIXED = "MIXED"
    UNKNOWN = "UNKNOWN"


class LanguageType(str, Enum):
    UZ = "UZ"
    RU = "RU"
    UNKNOWN = "UNKNOWN"


class FIOFormatType(str, Enum):
    FULL_NAME = "FULL_NAME"
    INITIALS = "INITIALS"
    PARTIAL = "PARTIAL"


class ExtractionMethod(str, Enum):
    LABEL_BASED = "LABEL_BASED"
    TABLE = "TABLE"
    REGEX = "REGEX"
    NER = "NER"
    LLM = "LLM"


class FIOCandidate(BaseModel):
    raw_text: str
    normalized: str
    script: ScriptType = ScriptType.UNKNOWN
    language: LanguageType = LanguageType.UNKNOWN
    format_type: FIOFormatType = FIOFormatType.PARTIAL
    extraction_method: ExtractionMethod = ExtractionMethod.REGEX

    source_type: str
    source_file: str
    attachment_number: Optional[int] = None
    page_num: int
    line_num: Optional[int] = None

    label_context: Optional[str] = None
    confidence: float = 0.0