import re
import tempfile
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from aafep.core.pipeline import run_pipeline
from aafep.core.pdf_text_extractor import PDFExtractionError
from aafep.schemas.document_schema import AttachmentFile, DocumentPackage, PDFFile


router = APIRouter(prefix="/api/v1", tags=["AAFEP"])


ALLOWED_EXTENSIONS = {".pdf"}


def _safe_filename(filename: str) -> str:
    name = Path(filename or "uploaded.pdf").name
    name = re.sub(r"[^A-Za-z0-9А-Яа-яЁёЎўҚқҒғҲҳ._\- ]+", "_", name)
    name = name.strip(" ._")

    if not name:
        return "uploaded.pdf"

    return name


def _validate_pdf_file(upload_file: UploadFile) -> None:
    filename = upload_file.filename or ""
    suffix = Path(filename).suffix.lower()

    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Only PDF files are supported. Invalid file: {filename}",
        )


def _parse_attachment_indexes(value: str | None) -> list[int | None]:
    if not value:
        return []

    if value.strip().lower() in {"string", "null", "none"}:
        return []

    items = [item.strip() for item in value.split(",")]
    parsed: list[int | None] = []

    for item in items:
        if not item:
            parsed.append(None)
            continue

        try:
            parsed.append(int(item))
        except ValueError:
            parsed.append(None)

    return parsed


async def _save_upload_file(upload_file: UploadFile, target_dir: Path, prefix: str) -> Path:
    _validate_pdf_file(upload_file)

    safe_name = _safe_filename(upload_file.filename or f"{prefix}.pdf")
    target_path = target_dir / f"{prefix}_{uuid4().hex}_{safe_name}"

    content = await upload_file.read()

    if not content:
        raise HTTPException(
            status_code=400,
            detail=f"Uploaded file is empty: {upload_file.filename}",
        )

    target_path.write_bytes(content)
    await upload_file.close()

    return target_path


def _build_document_package(
    task_id: str,
    main_path: Path,
    main_filename: str,
    attachment_paths: list[Path],
    attachment_files: list[UploadFile],
    attachment_indexes: list[int | None],
) -> DocumentPackage:
    main_pdf = PDFFile(
        file_id="main",
        path=str(main_path),
        filename=main_filename,
        metadata={},
    )

    attachments: list[AttachmentFile] = []

    for index, path in enumerate(attachment_paths):
        upload_file = attachment_files[index]
        original_filename = upload_file.filename or path.name

        declared_index = None

        if index < len(attachment_indexes):
            declared_index = attachment_indexes[index]

        attachments.append(
            AttachmentFile(
                file_id=f"att_{index + 1}",
                path=str(path),
                filename=original_filename,
                declared_index=declared_index,
                metadata={
                    "original_filename": original_filename,
                    "upload_order": index + 1,
                },
            )
        )

    return DocumentPackage(
        task_id=task_id,
        main_pdf=main_pdf,
        attachments=attachments,
    )


@router.get("/health")
def api_health_check():
    return {
        "status": "ok",
        "service": "AAFEP API",
        "version": "0.1.0",
    }


@router.post("/extract-fio")
async def extract_fio_from_documents(
    main_file: Annotated[UploadFile, File(description="Asosiy PDF hujjat")],
    attachments: Annotated[
        list[UploadFile] | None,
        File(description="Ilova PDF fayllar"),
    ] = None,
    task_id: Annotated[
        str | None,
        Form(description="Task ID. Bo‘sh bo‘lsa avtomatik yaratiladi"),
    ] = None,
    attachment_indexes: Annotated[
        str | None,
        Form(description="Ixtiyoriy. Masalan: 16,25,9"),
    ] = None,
):
    current_task_id = task_id or f"TASK-{uuid4().hex[:12].upper()}"
    attachment_uploads = attachments or []
    parsed_indexes = _parse_attachment_indexes(attachment_indexes)

    with tempfile.TemporaryDirectory(prefix="aafep_") as temp_dir:
        temp_path = Path(temp_dir)

        try:
            main_path = await _save_upload_file(
                upload_file=main_file,
                target_dir=temp_path,
                prefix="main",
            )

            attachment_paths: list[Path] = []

            for index, attachment in enumerate(attachment_uploads, start=1):
                saved_path = await _save_upload_file(
                    upload_file=attachment,
                    target_dir=temp_path,
                    prefix=f"attachment_{index}",
                )
                attachment_paths.append(saved_path)

            package = _build_document_package(
                task_id=current_task_id,
                main_path=main_path,
                main_filename=main_file.filename or "main.pdf",
                attachment_paths=attachment_paths,
                attachment_files=attachment_uploads,
                attachment_indexes=parsed_indexes,
            )

            result = run_pipeline(package)

            return result.model_dump(mode="json")

        except HTTPException:
            raise
        except PDFExtractionError as exc:
            raise HTTPException(
                status_code=422,
                detail=str(exc),
            ) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=f"Internal processing error: {str(exc)}",
            ) from exc