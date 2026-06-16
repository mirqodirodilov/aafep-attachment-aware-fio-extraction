from time import perf_counter

from aafep.config.settings import settings
from aafep.core.attachment_detector import AttachmentReference, detect_attachment_references
from aafep.core.attachment_resolver import resolve_attachment
from aafep.core.candidate_ranker import RankedResult, rank_fio_candidates
from aafep.core.fio_extractor import extract_fio_candidates
from aafep.core.pdf_text_extractor import (
    count_total_pages,
    extract_main_pdf,
    extract_many_attachments,
)
from aafep.schemas.document_schema import DocumentPackage, ExtractedDocument
from aafep.schemas.fio_schema import FIOCandidate
from aafep.schemas.result_schema import (
    AuditStep,
    FIOExtractionResult,
    PipelineFlags,
    PipelineStatus,
    ResolverInfo,
    SourceResultType,
)


def _audit(step: str, result: str, **details) -> AuditStep:
    return AuditStep(
        step=step,
        result=result,
        details=details,
    )


def _processing_time_ms(started_at: float) -> int:
    return int((perf_counter() - started_at) * 1000)


def _has_ocr_used(documents: list[ExtractedDocument]) -> bool:
    return any(document.ocr_used for document in documents)


def _all_documents(
    main_document: ExtractedDocument,
    extracted_attachments: dict[str, ExtractedDocument],
) -> list[ExtractedDocument]:
    return [main_document, *list(extracted_attachments.values())]


def _source_type_from_ranked(
    ranked: RankedResult,
    source_type: SourceResultType,
) -> SourceResultType:
    if not ranked.best_candidate:
        return SourceResultType.NOT_FOUND

    return source_type


def _status_from_ranked(ranked: RankedResult) -> PipelineStatus:
    if not ranked.best_candidate:
        return PipelineStatus.NOT_FOUND

    if ranked.needs_human_review:
        return PipelineStatus.NEEDS_REVIEW

    return PipelineStatus.SUCCESS


def _set_attachment_number(
    candidates: list[FIOCandidate],
    attachment_number: int,
) -> list[FIOCandidate]:
    updated: list[FIOCandidate] = []

    for candidate in candidates:
        if candidate.attachment_number is None:
            updated.append(
                candidate.model_copy(
                    update={"attachment_number": attachment_number}
                )
            )
        else:
            updated.append(candidate)

    return updated


def _deduplicate_references(
    references: list[AttachmentReference],
) -> list[AttachmentReference]:
    best_by_number: dict[int, AttachmentReference] = {}

    for reference in references:
        number = reference.normalized_number

        if number not in best_by_number:
            best_by_number[number] = reference
            continue

        if reference.parsed.confidence > best_by_number[number].parsed.confidence:
            best_by_number[number] = reference

    return sorted(
        best_by_number.values(),
        key=lambda item: (item.page_num, item.char_offset, item.normalized_number),
    )


def _infer_references_from_attachments(
    extracted_attachments: dict[str, ExtractedDocument],
) -> list[AttachmentReference]:
    references: list[AttachmentReference] = []

    for attachment_document in extracted_attachments.values():
        references.extend(detect_attachment_references(attachment_document))

    return _deduplicate_references(references)


def _build_success_result(
    task_id: str,
    ranked: RankedResult,
    source_type: SourceResultType,
    resolver: ResolverInfo,
    fallback_used: bool,
    ocr_used: bool,
    audit_trail: list[AuditStep],
    candidates: list[FIOCandidate],
    total_pages_scanned: int,
    attachments_checked: int,
    started_at: float,
) -> FIOExtractionResult:
    status = _status_from_ranked(ranked)

    audit_trail.append(
        _audit(
            "CANDIDATE_RANKED",
            "SUCCESS" if ranked.best_candidate else "NOT_FOUND",
            best_score=ranked.best_score,
            selection_reason=ranked.selection_reason,
            needs_human_review=ranked.needs_human_review,
        )
    )

    return FIOExtractionResult(
        task_id=task_id,
        status=status,
        fio=ranked.best_candidate,
        source_type=_source_type_from_ranked(ranked, source_type),
        confidence=ranked.best_score,
        resolver=resolver,
        flags=PipelineFlags(
            fallback_used=fallback_used,
            ocr_used=ocr_used,
            needs_human_review=ranked.needs_human_review,
            multiple_candidates=ranked.multiple_candidates,
        ),
        candidates=candidates,
        audit_trail=audit_trail,
        processing_meta={
            "total_pages_scanned": total_pages_scanned,
            "attachments_checked": attachments_checked,
            "processing_time_ms": _processing_time_ms(started_at),
        },
    )


def _build_not_found_result(
    task_id: str,
    audit_trail: list[AuditStep],
    total_pages_scanned: int,
    attachments_checked: int,
    started_at: float,
    ocr_used: bool = False,
    fallback_used: bool = True,
) -> FIOExtractionResult:
    audit_trail.append(
        _audit(
            "FINAL_RESULT",
            "NOT_FOUND",
            message="F.I.Sh. main document va attachments ichidan topilmadi",
        )
    )

    return FIOExtractionResult(
        task_id=task_id,
        status=PipelineStatus.NOT_FOUND,
        fio=None,
        source_type=SourceResultType.NOT_FOUND,
        confidence=0.0,
        resolver=ResolverInfo(),
        flags=PipelineFlags(
            fallback_used=fallback_used,
            ocr_used=ocr_used,
            needs_human_review=True,
            multiple_candidates=False,
        ),
        candidates=[],
        audit_trail=audit_trail,
        processing_meta={
            "total_pages_scanned": total_pages_scanned,
            "attachments_checked": attachments_checked,
            "processing_time_ms": _processing_time_ms(started_at),
        },
    )


def _rank_main_candidates(
    candidates: list[FIOCandidate],
) -> RankedResult:
    return rank_fio_candidates(
        candidates=candidates,
        preferred_attachment_number=None,
        prefer_attachment=False,
        resolver_score=1.0,
        ocr_confidence=1.0,
        fallback_used=False,
        human_review_threshold=settings.human_review_confidence,
    )


def _rank_referenced_candidates(
    candidates: list[FIOCandidate],
    attachment_number: int,
    resolver_score: float,
) -> RankedResult:
    return rank_fio_candidates(
        candidates=candidates,
        preferred_attachment_number=attachment_number,
        prefer_attachment=True,
        resolver_score=resolver_score,
        ocr_confidence=1.0,
        fallback_used=False,
        human_review_threshold=settings.human_review_confidence,
    )


def _rank_fallback_candidates(
    candidates: list[FIOCandidate],
) -> RankedResult:
    return rank_fio_candidates(
        candidates=candidates,
        preferred_attachment_number=None,
        prefer_attachment=True,
        resolver_score=1.0,
        ocr_confidence=1.0,
        fallback_used=True,
        human_review_threshold=settings.human_review_confidence,
    )


def _process_references(
    package: DocumentPackage,
    references: list[AttachmentReference],
    extracted_attachments: dict[str, ExtractedDocument],
    main_candidates: list[FIOCandidate],
    audit_trail: list[AuditStep],
    ocr_used: bool,
    total_pages: int,
    started_at: float,
) -> FIOExtractionResult | None:
    for reference in sorted(references, key=lambda item: item.parsed.confidence, reverse=True):
        resolved = resolve_attachment(
            reference=reference.parsed,
            attachments=package.attachments,
            extracted_attachments=extracted_attachments,
            min_score=settings.attachment_match_min_score,
        )

        if not resolved:
            audit_trail.append(
                _audit(
                    "ATTACHMENT_RESOLVE",
                    "NOT_FOUND",
                    reference=reference.raw_text,
                    attachment_number=reference.normalized_number,
                )
            )
            continue

        audit_trail.append(
            _audit(
                "ATTACHMENT_RESOLVE",
                "SUCCESS",
                reference=reference.raw_text,
                attachment_number=reference.normalized_number,
                source_file=resolved.attachment_file.filename,
                match_method=resolved.match_method.value,
                match_score=resolved.match_score,
            )
        )

        if not resolved.extracted_document:
            audit_trail.append(
                _audit(
                    "REFERENCED_ATTACHMENT_TEXT",
                    "NOT_FOUND",
                    source_file=resolved.attachment_file.filename,
                )
            )
            continue

        attachment_candidates = extract_fio_candidates(resolved.extracted_document)
        attachment_candidates = _set_attachment_number(
            attachment_candidates,
            reference.normalized_number,
        )

        audit_trail.append(
            _audit(
                "REFERENCED_ATTACHMENT_FIO_SEARCH",
                "FOUND" if attachment_candidates else "NOT_FOUND",
                source_file=resolved.attachment_file.filename,
                count=len(attachment_candidates),
            )
        )

        if not attachment_candidates:
            continue

        all_candidates = attachment_candidates + main_candidates

        ranked = _rank_referenced_candidates(
            candidates=all_candidates,
            attachment_number=reference.normalized_number,
            resolver_score=resolved.match_score,
        )

        return _build_success_result(
            task_id=package.task_id,
            ranked=ranked,
            source_type=SourceResultType.REFERENCED_ATTACHMENT,
            resolver=ResolverInfo(
                reference_found=True,
                reference_text=reference.raw_text,
                attachment_number=reference.normalized_number,
                match_method=resolved.match_method.value,
                match_score=resolved.match_score,
            ),
            fallback_used=False,
            ocr_used=ocr_used,
            audit_trail=audit_trail,
            candidates=all_candidates,
            total_pages_scanned=total_pages,
            attachments_checked=len(package.attachments),
            started_at=started_at,
        )

    return None


def run_pipeline(package: DocumentPackage) -> FIOExtractionResult:
    started_at = perf_counter()
    audit_trail: list[AuditStep] = []

    main_document = extract_main_pdf(package.main_pdf)

    audit_trail.append(
        _audit(
            "MAIN_PDF_EXTRACTED",
            "SUCCESS",
            filename=main_document.filename,
            pages=len(main_document.pages),
            is_scanned=main_document.is_scanned,
            ocr_used=main_document.ocr_used,
        )
    )

    extracted_attachments = extract_many_attachments(package.attachments)

    audit_trail.append(
        _audit(
            "ATTACHMENTS_EXTRACTED",
            "SUCCESS",
            count=len(extracted_attachments),
            files=[document.filename for document in extracted_attachments.values()],
        )
    )

    documents = _all_documents(main_document, extracted_attachments)
    total_pages = count_total_pages(documents)
    ocr_used = _has_ocr_used(documents)

    main_candidates = extract_fio_candidates(main_document)

    audit_trail.append(
        _audit(
            "MAIN_FIO_SEARCH",
            "FOUND" if main_candidates else "NOT_FOUND",
            count=len(main_candidates),
        )
    )

    main_references = detect_attachment_references(main_document)

    audit_trail.append(
        _audit(
            "ATTACHMENT_REFERENCES_DETECTED",
            "FOUND" if main_references else "NOT_FOUND",
            count=len(main_references),
            references=[reference.raw_text for reference in main_references],
            source="MAIN_DOC",
        )
    )

    references = main_references

    if not references:
        inferred_references = _infer_references_from_attachments(extracted_attachments)

        audit_trail.append(
            _audit(
                "ATTACHMENT_REFERENCES_INFERRED",
                "FOUND" if inferred_references else "NOT_FOUND",
                count=len(inferred_references),
                references=[reference.raw_text for reference in inferred_references],
                source="ATTACHMENT_SELF_MARKER",
            )
        )

        references = inferred_references

    if references:
        referenced_result = _process_references(
            package=package,
            references=references,
            extracted_attachments=extracted_attachments,
            main_candidates=main_candidates,
            audit_trail=audit_trail,
            ocr_used=ocr_used,
            total_pages=total_pages,
            started_at=started_at,
        )

        if referenced_result:
            return referenced_result

    if main_candidates and not references:
        ranked = _rank_main_candidates(main_candidates)

        return _build_success_result(
            task_id=package.task_id,
            ranked=ranked,
            source_type=SourceResultType.MAIN_DOC,
            resolver=ResolverInfo(
                reference_found=False,
                reference_text=None,
                attachment_number=None,
                match_method=None,
                match_score=0.0,
            ),
            fallback_used=False,
            ocr_used=ocr_used,
            audit_trail=audit_trail,
            candidates=main_candidates,
            total_pages_scanned=total_pages,
            attachments_checked=len(package.attachments),
            started_at=started_at,
        )

    fallback_candidates: list[FIOCandidate] = []

    for attachment_document in extracted_attachments.values():
        fallback_candidates.extend(extract_fio_candidates(attachment_document))

    audit_trail.append(
        _audit(
            "ALL_ATTACHMENTS_FALLBACK_SEARCH",
            "FOUND" if fallback_candidates else "NOT_FOUND",
            count=len(fallback_candidates),
        )
    )

    if fallback_candidates:
        ranked = _rank_fallback_candidates(fallback_candidates)

        return _build_success_result(
            task_id=package.task_id,
            ranked=ranked,
            source_type=SourceResultType.ALL_ATTACHMENTS_SCAN,
            resolver=ResolverInfo(
                reference_found=bool(references),
                reference_text=references[0].raw_text if references else None,
                attachment_number=references[0].normalized_number if references else None,
                match_method="FALLBACK_ALL",
                match_score=0.30,
            ),
            fallback_used=True,
            ocr_used=ocr_used,
            audit_trail=audit_trail,
            candidates=fallback_candidates,
            total_pages_scanned=total_pages,
            attachments_checked=len(package.attachments),
            started_at=started_at,
        )

    return _build_not_found_result(
        task_id=package.task_id,
        audit_trail=audit_trail,
        total_pages_scanned=total_pages,
        attachments_checked=len(package.attachments),
        started_at=started_at,
        ocr_used=ocr_used,
        fallback_used=True,
    )