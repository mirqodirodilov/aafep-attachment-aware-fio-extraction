from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from aafep.schemas.fio_schema import FIOCandidate


class PipelineStatus(str, Enum):
    SUCCESS = "SUCCESS"
    PARTIAL = "PARTIAL"
    NOT_FOUND = "NOT_FOUND"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class SourceResultType(str, Enum):
    MAIN_DOC = "MAIN_DOC"
    REFERENCED_ATTACHMENT = "REFERENCED_ATTACHMENT"
    ALL_ATTACHMENTS_SCAN = "ALL_ATTACHMENTS_SCAN"
    LLM_FALLBACK = "LLM_FALLBACK"
    NOT_FOUND = "NOT_FOUND"


class AuditStep(BaseModel):
    step: str
    result: str
    details: dict[str, Any] = Field(default_factory=dict)


class ResolverInfo(BaseModel):
    reference_found: bool = False
    reference_text: Optional[str] = None
    attachment_number: Optional[int] = None
    match_method: Optional[str] = None
    match_score: float = 0.0


class PipelineFlags(BaseModel):
    fallback_used: bool = False
    ocr_used: bool = False
    needs_human_review: bool = False
    multiple_candidates: bool = False


class FIOExtractionResult(BaseModel):
    task_id: str
    status: PipelineStatus

    fio: Optional[FIOCandidate] = None
    source_type: SourceResultType = SourceResultType.NOT_FOUND

    confidence: float = 0.0
    resolver: ResolverInfo = Field(default_factory=ResolverInfo)
    flags: PipelineFlags = Field(default_factory=PipelineFlags)

    candidates: list[FIOCandidate] = Field(default_factory=list)
    audit_trail: list[AuditStep] = Field(default_factory=list)

    processing_meta: dict[str, Any] = Field(default_factory=dict)