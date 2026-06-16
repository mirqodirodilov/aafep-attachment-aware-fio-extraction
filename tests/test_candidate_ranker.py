from aafep.core.candidate_ranker import (
    calculate_candidate_score,
    choose_best_fio,
    rank_fio_candidates,
)
from aafep.schemas.fio_schema import (
    ExtractionMethod,
    FIOCandidate,
    FIOFormatType,
    LanguageType,
    ScriptType,
)


def make_candidate(
    raw_text: str,
    confidence: float,
    method: ExtractionMethod,
    source_type: str = "ATTACHMENT",
    attachment_number: int | None = 16,
    format_type: FIOFormatType = FIOFormatType.FULL_NAME,
) -> FIOCandidate:
    return FIOCandidate(
        raw_text=raw_text,
        normalized=raw_text.upper(),
        script=ScriptType.LATIN,
        language=LanguageType.UZ,
        format_type=format_type,
        extraction_method=method,
        source_type=source_type,
        source_file="test.pdf",
        attachment_number=attachment_number,
        page_num=1,
        line_num=None,
        label_context=None,
        confidence=confidence,
    )


def test_label_based_candidate_gets_high_score():
    candidate = make_candidate(
        raw_text="Karimov Jasur Abdullayevich",
        confidence=0.95,
        method=ExtractionMethod.LABEL_BASED,
    )

    score = calculate_candidate_score(candidate)

    assert score.final_score >= 0.90
    assert score.method_weight == 1.0
    assert score.format_weight == 1.0


def test_table_candidate_scores_higher_than_regex_candidate():
    table_candidate = make_candidate(
        raw_text="Karimov Jasur Abdullayevich",
        confidence=0.85,
        method=ExtractionMethod.TABLE,
    )

    regex_candidate = make_candidate(
        raw_text="Aliyev Sardor Akmalovich",
        confidence=0.70,
        method=ExtractionMethod.REGEX,
    )

    ranked = rank_fio_candidates([regex_candidate, table_candidate])

    assert ranked.best_candidate is not None
    assert ranked.best_candidate.raw_text == "Karimov Jasur Abdullayevich"


def test_preferred_attachment_number_gets_priority():
    wrong_attachment_candidate = make_candidate(
        raw_text="Aliyev Sardor Akmalovich",
        confidence=0.95,
        method=ExtractionMethod.LABEL_BASED,
        attachment_number=5,
    )

    correct_attachment_candidate = make_candidate(
        raw_text="Karimov Jasur Abdullayevich",
        confidence=0.95,
        method=ExtractionMethod.LABEL_BASED,
        attachment_number=16,
    )

    ranked = rank_fio_candidates(
        [wrong_attachment_candidate, correct_attachment_candidate],
        preferred_attachment_number=16,
    )

    assert ranked.best_candidate is not None
    assert ranked.best_candidate.raw_text == "Karimov Jasur Abdullayevich"
    assert ranked.needs_human_review is False


def test_main_doc_loses_when_preferred_attachment_exists():
    main_candidate = make_candidate(
        raw_text="Aliyev Sardor Akmalovich",
        confidence=0.95,
        method=ExtractionMethod.LABEL_BASED,
        source_type="MAIN_DOC",
        attachment_number=None,
    )

    attachment_candidate = make_candidate(
        raw_text="Karimov Jasur Abdullayevich",
        confidence=0.95,
        method=ExtractionMethod.LABEL_BASED,
        source_type="ATTACHMENT",
        attachment_number=16,
    )

    ranked = rank_fio_candidates(
        [main_candidate, attachment_candidate],
        preferred_attachment_number=16,
    )

    assert ranked.best_candidate is not None
    assert ranked.best_candidate.raw_text == "Karimov Jasur Abdullayevich"


def test_initials_score_lower_than_full_name():
    initials_candidate = make_candidate(
        raw_text="Karimov J.A.",
        confidence=0.60,
        method=ExtractionMethod.REGEX,
        format_type=FIOFormatType.INITIALS,
    )

    full_name_candidate = make_candidate(
        raw_text="Karimov Jasur Abdullayevich",
        confidence=0.70,
        method=ExtractionMethod.REGEX,
        format_type=FIOFormatType.FULL_NAME,
    )

    ranked = rank_fio_candidates([initials_candidate, full_name_candidate])

    assert ranked.best_candidate is not None
    assert ranked.best_candidate.raw_text == "Karimov Jasur Abdullayevich"


def test_low_score_triggers_human_review():
    candidate = make_candidate(
        raw_text="Karimov J.A.",
        confidence=0.40,
        method=ExtractionMethod.REGEX,
        format_type=FIOFormatType.INITIALS,
    )

    ranked = rank_fio_candidates([candidate])

    assert ranked.needs_human_review is True


def test_close_scores_trigger_human_review():
    candidate_1 = make_candidate(
        raw_text="Karimov Jasur Abdullayevich",
        confidence=0.95,
        method=ExtractionMethod.LABEL_BASED,
        attachment_number=16,
    )

    candidate_2 = make_candidate(
        raw_text="Aliyev Sardor Akmalovich",
        confidence=0.95,
        method=ExtractionMethod.LABEL_BASED,
        attachment_number=16,
    )

    ranked = rank_fio_candidates(
        [candidate_1, candidate_2],
        preferred_attachment_number=16,
    )

    assert ranked.multiple_candidates is True
    assert ranked.needs_human_review is True


def test_empty_candidates_returns_review_result():
    ranked = rank_fio_candidates([])

    assert ranked.best_candidate is None
    assert ranked.best_score == 0.0
    assert ranked.needs_human_review is True


def test_choose_best_fio_returns_candidate():
    candidate = make_candidate(
        raw_text="Karimov Jasur Abdullayevich",
        confidence=0.95,
        method=ExtractionMethod.LABEL_BASED,
    )

    best = choose_best_fio([candidate])

    assert best is not None
    assert best.raw_text == "Karimov Jasur Abdullayevich"


def test_ocr_confidence_reduces_score():
    candidate = make_candidate(
        raw_text="Karimov Jasur Abdullayevich",
        confidence=0.95,
        method=ExtractionMethod.LABEL_BASED,
    )

    normal_score = calculate_candidate_score(candidate, ocr_confidence=1.0)
    ocr_score = calculate_candidate_score(candidate, ocr_confidence=0.70)

    assert ocr_score.final_score < normal_score.final_score


def test_fallback_reduces_score():
    candidate = make_candidate(
        raw_text="Karimov Jasur Abdullayevich",
        confidence=0.95,
        method=ExtractionMethod.LABEL_BASED,
    )

    normal_score = calculate_candidate_score(candidate, fallback_used=False)
    fallback_score = calculate_candidate_score(candidate, fallback_used=True)

    assert fallback_score.final_score < normal_score.final_score