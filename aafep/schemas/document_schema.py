from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    MAIN_DOC = "MAIN_DOC"
    ATTACHMENT = "ATTACHMENT"


class PackageType(str, Enum):
    SPLIT_FILES = "SPLIT_FILES"
    SINGLE_PDF_WITH_APPENDIX = "SINGLE_PDF_WITH_APPENDIX"


class PDFFile(BaseModel):
    file_id: str
    path: str
    filename: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class AttachmentFile(PDFFile):
    declared_index: Optional[int] = None


class DocumentPackage(BaseModel):
    task_id: str
    main_pdf: PDFFile
    attachments: list[AttachmentFile] = Field(default_factory=list)
    package_type: PackageType = PackageType.SPLIT_FILES


class ExtractedPage(BaseModel):
    page_num: int
    raw_text: str = ""
    normalized_text: str = ""
    tables: list[list[list[str]]] = Field(default_factory=list)
    confidence_score: float = 1.0


class ExtractedDocument(BaseModel):
    file_id: str
    filename: str
    path: str
    source_type: SourceType
    declared_index: Optional[int] = None
    is_scanned: bool = False
    ocr_used: bool = False
    pages: list[ExtractedPage] = Field(default_factory=list)