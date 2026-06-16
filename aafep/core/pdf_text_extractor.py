from pathlib import Path
from typing import Union

import fitz
import pdfplumber

from aafep.config.settings import settings
from aafep.schemas.document_schema import (
    AttachmentFile,
    ExtractedDocument,
    ExtractedPage,
    PDFFile,
    SourceType,
)
from aafep.utils.text_normalizer import normalize_for_search, normalize_spaces


PDFInputFile = Union[PDFFile, AttachmentFile]


class PDFExtractionError(Exception):
    pass


def _is_probably_scanned(pages: list[ExtractedPage]) -> bool:
    if not pages:
        return True

    total_text = " ".join(page.raw_text for page in pages).strip()

    if len(total_text) < 50:
        return True

    non_empty_pages = [
        page for page in pages
        if len(page.raw_text.strip()) >= 20
    ]

    return len(non_empty_pages) == 0


def _extract_text_pages_with_pymupdf(path: Path) -> list[str]:
    texts: list[str] = []

    doc = fitz.open(str(path))

    try:
        for page in doc:
            text = page.get_text("text") or ""
            texts.append(normalize_spaces(text))
    finally:
        doc.close()

    return texts


def _extract_text_pages_with_pdfplumber(path: Path) -> list[str]:
    texts: list[str] = []

    try:
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                texts.append(normalize_spaces(text))
    except Exception:
        return []

    return texts


def _extract_tables_with_pdfplumber(path: Path) -> dict[int, list[list[list[str]]]]:
    result: dict[int, list[list[list[str]]]] = {}

    try:
        with pdfplumber.open(str(path)) as pdf:
            for page_index, page in enumerate(pdf.pages, start=1):
                page_tables: list[list[list[str]]] = []

                try:
                    raw_tables = page.extract_tables() or []
                except Exception:
                    raw_tables = []

                for table in raw_tables:
                    cleaned_table: list[list[str]] = []

                    for row in table:
                        cleaned_row: list[str] = []

                        for cell in row:
                            if cell is None:
                                cleaned_row.append("")
                            else:
                                cleaned_row.append(normalize_spaces(str(cell)))

                        cleaned_table.append(cleaned_row)

                    if cleaned_table:
                        page_tables.append(cleaned_table)

                result[page_index] = page_tables
    except Exception:
        return {}

    return result


def _quality_score(text: str) -> int:
    if not text:
        return 0

    letters = sum(1 for char in text if char.isalpha())
    digits = sum(1 for char in text if char.isdigit())
    spaces = sum(1 for char in text if char.isspace())

    known_tokens = [
        "ilova",
        "илова",
        "приложение",
        "f.i.sh",
        "fish",
        "fio",
        "ф.и.о",
        "фио",
        "karimov",
        "каримов",
    ]

    lowered = text.lower()
    token_score = sum(50 for token in known_tokens if token in lowered)

    return letters * 3 + digits * 2 + spaces + token_score


def _choose_better_text(pymupdf_text: str, pdfplumber_text: str) -> str:
    pymupdf_score = _quality_score(pymupdf_text)
    pdfplumber_score = _quality_score(pdfplumber_text)

    if pymupdf_score == 0 and pdfplumber_score > 0:
        return pdfplumber_text

    if pdfplumber_score > pymupdf_score * 1.5:
        return pdfplumber_text

    return pymupdf_text


def _build_extracted_document(
    file: PDFInputFile,
    source_type: SourceType,
    pymupdf_texts: list[str],
    pdfplumber_texts: list[str],
    tables_by_page: dict[int, list[list[list[str]]]],
) -> ExtractedDocument:
    max_pages = max(len(pymupdf_texts), len(pdfplumber_texts))
    pages: list[ExtractedPage] = []

    for index in range(max_pages):
        pymupdf_text = pymupdf_texts[index] if index < len(pymupdf_texts) else ""
        pdfplumber_text = pdfplumber_texts[index] if index < len(pdfplumber_texts) else ""

        raw_text = _choose_better_text(pymupdf_text, pdfplumber_text)
        raw_text = normalize_spaces(raw_text)
        normalized_text = normalize_for_search(raw_text)

        page_num = index + 1

        pages.append(
            ExtractedPage(
                page_num=page_num,
                raw_text=raw_text,
                normalized_text=normalized_text,
                tables=tables_by_page.get(page_num, []),
                confidence_score=1.0,
            )
        )

    return ExtractedDocument(
        file_id=file.file_id,
        filename=file.filename,
        path=file.path,
        source_type=source_type,
        declared_index=getattr(file, "declared_index", None),
        is_scanned=_is_probably_scanned(pages),
        ocr_used=False,
        pages=pages,
    )


def extract_pdf_text(file: PDFInputFile, source_type: SourceType) -> ExtractedDocument:
    path = Path(file.path)

    if not path.exists():
        raise PDFExtractionError(f"PDF file not found: {file.path}")

    try:
        pymupdf_texts = _extract_text_pages_with_pymupdf(path)
    except Exception as exc:
        raise PDFExtractionError(f"PyMuPDF extraction failed: {file.path}") from exc

    pdfplumber_texts = _extract_text_pages_with_pdfplumber(path)
    tables_by_page = _extract_tables_with_pdfplumber(path)

    return _build_extracted_document(
        file=file,
        source_type=source_type,
        pymupdf_texts=pymupdf_texts,
        pdfplumber_texts=pdfplumber_texts,
        tables_by_page=tables_by_page,
    )


def extract_main_pdf(file: PDFFile) -> ExtractedDocument:
    return extract_pdf_text(file=file, source_type=SourceType.MAIN_DOC)


def extract_attachment_pdf(file: AttachmentFile) -> ExtractedDocument:
    return extract_pdf_text(file=file, source_type=SourceType.ATTACHMENT)


def extract_many_attachments(files: list[AttachmentFile]) -> dict[str, ExtractedDocument]:
    extracted: dict[str, ExtractedDocument] = {}

    for file in files:
        extracted[file.file_id] = extract_attachment_pdf(file)

    return extracted


def count_total_pages(documents: list[ExtractedDocument]) -> int:
    return sum(len(document.pages) for document in documents)


def has_ocr_enabled() -> bool:
    return bool(settings.ocr_enabled)