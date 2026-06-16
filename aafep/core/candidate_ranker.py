from typing import Optional

from pydantic import BaseModel, Field

from aafep.schemas.fio_schema import (
    ExtractionMethod,
    FIOCandidate,
    FIOFormatType,
)


class CandidateScore(BaseModel):
    candidate: FIOCandidate
    final_score: float
    method_weight: float
    source_weight: float
    format_weight: float
    resolver_score: float
    ocr_confidence: float
    fallback_penalty: float


class RankedResult(BaseModel):
    best_candidate: Optional[FIOCandidate] = None
    best_score: float = 0.0
    runner_ups: list[FIOCandidate] = Field(default_factory=list)
    scored_candidates: list[CandidateScore] = Field(default_factory=list)
    selection_reason: str = ""
    needs_human_review: bool = True
    multiple_candidates: bool = False


METHOD_WEIGHTS = {
    ExtractionMethod.LABEL_BASED: 1.00,
    ExtractionMethod.TABLE: 0.90,
    ExtractionMethod.REGEX: 0.70,
    ExtractionMethod.NER: 0.60,
    ExtractionMethod.LLM: 0.50,
}


FORMAT_WEIGHTS = {
    FIOFormatType.FULL_NAME: 1.00,
    FIOFormatType.INITIALS: 0.65,
    FIOFormatType.PARTIAL: 0.45,
}


def _clamp_score(value: float) -> float:
    return max(0.0, min(1.0, round(value, 4)))


def _get_method_weight(candidate: FIOCandidate) -> float:
    return METHOD_WEIGHTS.get(candidate.extraction_method, 0.50)


def _get_format_weight(candidate: FIOCandidate) -> float:
    return FORMAT_WEIGHTS.get(candidate.format_type, 0.45)


def _get_source_weight(
    candidate: FIOCandidate,
    preferred_attachment_number: Optional[int] = None,
    prefer_attachment: bool = True,
) -> float:
    source_type = candidate.source_type.upper()

    if preferred_attachment_number is not None:
        if candidate.attachment_number == preferred_attachment_number:
            return 1.00

        if source_type == "ATTACHMENT":
            return 0.75

        return 0.65

    if prefer_attachment and source_type == "ATTACHMENT":
        return 0.95

    if source_type == "MAIN_DOC":
        return 0.90

    return 0.75


def calculate_candidate_score(
    candidate: FIOCandidate,
    preferred_attachment_number: Optional[int] = None,
    prefer_attachment: bool = True,
    resolver_score: float = 1.0,
    ocr_confidence: float = 1.0,
    fallback_used: bool = False,
) -> CandidateScore:
    method_weight = _get_method_weight(candidate)
    format_weight = _get_format_weight(candidate)
    source_weight = _get_source_weight(
        candidate=candidate,
        preferred_attachment_number=preferred_attachment_number,
        prefer_attachment=prefer_attachment,
    )

    safe_resolver_score = _clamp_score(resolver_score)
    safe_ocr_confidence = _clamp_score(ocr_confidence)
    fallback_penalty = 0.90 if fallback_used else 1.00

    final_score = (
        candidate.confidence
        * method_weight
        * source_weight
        * format_weight
        * safe_resolver_score
        * safe_ocr_confidence
        * fallback_penalty
    )

    return CandidateScore(
        candidate=candidate,
        final_score=_clamp_score(final_score),
        method_weight=method_weight,
        source_weight=source_weight,
        format_weight=format_weight,
        resolver_score=safe_resolver_score,
        ocr_confidence=safe_ocr_confidence,
        fallback_penalty=fallback_penalty,
    )


def _selection_reason(score: CandidateScore) -> str:
    candidate = score.candidate

    parts = [
        f"method={candidate.extraction_method.value}",
        f"source={candidate.source_type}",
        f"format={candidate.format_type.value}",
        f"score={score.final_score}",
    ]

    if candidate.attachment_number is not None:
        parts.append(f"attachment_number={candidate.attachment_number}")

    return "; ".join(parts)


def _is_preferred_attachment(
    score: CandidateScore,
    preferred_attachment_number: Optional[int],
) -> bool:
    if preferred_attachment_number is None:
        return False

    return score.candidate.attachment_number == preferred_attachment_number


def _close_score_requires_review(
    best: CandidateScore,
    second: CandidateScore,
    preferred_attachment_number: Optional[int],
) -> bool:
    score_gap = best.final_score - second.final_score

    if score_gap >= 0.08:
        return False

    best_is_preferred = _is_preferred_attachment(best, preferred_attachment_number)
    second_is_preferred = _is_preferred_attachment(second, preferred_attachment_number)

    if best_is_preferred and not second_is_preferred:
        return False

    return True


def rank_fio_candidates(
    candidates: list[FIOCandidate],
    preferred_attachment_number: Optional[int] = None,
    prefer_attachment: bool = True,
    resolver_score: float = 1.0,
    ocr_confidence: float = 1.0,
    fallback_used: bool = False,
    human_review_threshold: float = 0.60,
) -> RankedResult:
    if not candidates:
        return RankedResult(
            best_candidate=None,
            best_score=0.0,
            runner_ups=[],
            scored_candidates=[],
            selection_reason="No FIO candidates found",
            needs_human_review=True,
            multiple_candidates=False,
        )

    scored = [
        calculate_candidate_score(
            candidate=candidate,
            preferred_attachment_number=preferred_attachment_number,
            prefer_attachment=prefer_attachment,
            resolver_score=resolver_score,
            ocr_confidence=ocr_confidence,
            fallback_used=fallback_used,
        )
        for candidate in candidates
    ]

    scored.sort(key=lambda item: item.final_score, reverse=True)

    best = scored[0]
    runner_ups = [item.candidate for item in scored[1:]]
    multiple_candidates = len(scored) > 1
    needs_human_review = best.final_score < human_review_threshold

    if multiple_candidates and len(scored) >= 2:
        if _close_score_requires_review(best, scored[1], preferred_attachment_number):
            needs_human_review = True

    return RankedResult(
        best_candidate=best.candidate,
        best_score=best.final_score,
        runner_ups=runner_ups,
        scored_candidates=scored,
        selection_reason=_selection_reason(best),
        needs_human_review=needs_human_review,
        multiple_candidates=multiple_candidates,
    )


def choose_best_fio(
    candidates: list[FIOCandidate],
    preferred_attachment_number: Optional[int] = None,
    prefer_attachment: bool = True,
) -> Optional[FIOCandidate]:
    ranked = rank_fio_candidates(
        candidates=candidates,
        preferred_attachment_number=preferred_attachment_number,
        prefer_attachment=prefer_attachment,
    )

    return ranked.best_candidate