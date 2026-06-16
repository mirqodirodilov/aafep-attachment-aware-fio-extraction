import json
import sys
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests


BASE_URL = "http://127.0.0.1:8000"
ENDPOINT = f"{BASE_URL}/api/v1/extract-fio"

PROJECT_ROOT = Path(__file__).resolve().parent
ZIP_PATH = PROJECT_ROOT / "aafep_test_pdfs.zip"
EXTRACT_DIR = PROJECT_ROOT / "data" / "samples" / "aafep_test_pdfs"


@dataclass
class ExpectedResult:
    status: str
    source_type: str
    fio_raw_text: str | None = None
    attachment_number: int | None = None
    match_method: str | None = None
    fallback_used: bool | None = None


@dataclass
class ApiTestCase:
    name: str
    task_id: str
    main_file: str
    attachments: list[str]
    attachment_indexes: str | None
    expected: ExpectedResult


TEST_CASES = [
    ApiTestCase(
        name="01 metadata declared_index orqali referenced attachment topish",
        task_id="TASK-001",
        main_file="01_metadata_declared_index/main_01_ilova16.pdf",
        attachments=[
            "01_metadata_declared_index/namuna_without_number.pdf",
        ],
        attachment_indexes="16",
        expected=ExpectedResult(
            status="SUCCESS",
            source_type="REFERENCED_ATTACHMENT",
            fio_raw_text="Karimov Jasur Abdullayevich",
            attachment_number=16,
            match_method="METADATA",
            fallback_used=False,
        ),
    ),
    ApiTestCase(
        name="02 russian Приложение 9 va filename match",
        task_id="TASK-002",
        main_file="02_filename_match_russian/main_02_prilozhenie9.pdf",
        attachments=[
            "02_filename_match_russian/attachment_9.pdf",
        ],
        attachment_indexes=None,
        expected=ExpectedResult(
            status="SUCCESS",
            source_type="REFERENCED_ATTACHMENT",
            fio_raw_text="Каримов Жасур Абдуллаевич",
            attachment_number=9,
            match_method="FILENAME",
            fallback_used=False,
        ),
    ),
    ApiTestCase(
        name="03 unknown_name.pdf ichidagi ILOVA 25 header orqali match",
        task_id="TASK-003",
        main_file="03_header_match_unknown_name/main_03_ilova25.pdf",
        attachments=[
            "03_header_match_unknown_name/unknown_name.pdf",
        ],
        attachment_indexes=None,
        expected=ExpectedResult(
            status="SUCCESS",
            source_type="REFERENCED_ATTACHMENT",
            fio_raw_text="Aliyev Sardor Akmalovich",
            attachment_number=25,
            match_method="HEADER",
            fallback_used=False,
        ),
    ),
    ApiTestCase(
        name="04 main document ichidan FIO olish",
        task_id="TASK-004",
        main_file="04_main_only/main_04_main_has_fio.pdf",
        attachments=[],
        attachment_indexes=None,
        expected=ExpectedResult(
            status="SUCCESS",
            source_type="MAIN_DOC",
            fio_raw_text="Nishonov Behruz Anvarovich",
            attachment_number=None,
            match_method=None,
            fallback_used=False,
        ),
    ),
    ApiTestCase(
        name="05 reference yo'q, attachmentlardan fallback scan",
        task_id="TASK-005",
        main_file="05_fallback_all_attachments/main_05_no_reference_no_fio.pdf",
        attachments=[
            "05_fallback_all_attachments/random_attachment.pdf",
        ],
        attachment_indexes=None,
        expected=ExpectedResult(
            status="SUCCESS",
            source_type="ALL_ATTACHMENTS_SCAN",
            fio_raw_text="Usmonov Diyor Bekzodovich",
            attachment_number=None,
            match_method="FALLBACK_ALL",
            fallback_used=True,
        ),
    ),
    ApiTestCase(
        name="06 main documentda boshqa FIO bor, referenced attachment priority",
        task_id="TASK-006",
        main_file="06_priority_main_vs_attachment/main_06_priority.pdf",
        attachments=[
            "06_priority_main_vs_attachment/ilova-16-priority.pdf",
        ],
        attachment_indexes="16",
        expected=ExpectedResult(
            status="SUCCESS",
            source_type="REFERENCED_ATTACHMENT",
            fio_raw_text="Karimov Jasur Abdullayevich",
            attachment_number=16,
            match_method="METADATA",
            fallback_used=False,
        ),
    ),
    ApiTestCase(
        name="07 bir nechta attachment ichidan Ilova-25 ni topish",
        task_id="TASK-007",
        main_file="07_multiple_attachments/main_07_multiple.pdf",
        attachments=[
            "07_multiple_attachments/ilova-16.pdf",
            "07_multiple_attachments/namuna.pdf",
            "07_multiple_attachments/attachment_9.pdf",
        ],
        attachment_indexes=None,
        expected=ExpectedResult(
            status="SUCCESS",
            source_type="REFERENCED_ATTACHMENT",
            fio_raw_text="Xasanov Shohruh Murodovich",
            attachment_number=25,
            match_method="HEADER",
            fallback_used=False,
        ),
    ),
]


def print_line() -> None:
    print("=" * 110)


def print_small_line() -> None:
    print("-" * 110)


def ensure_zip_extracted() -> None:
    EXTRACT_DIR.mkdir(parents=True, exist_ok=True)

    already_extracted = any(EXTRACT_DIR.rglob("*.pdf"))

    if already_extracted:
        print(f"PDF folder tayyor: {EXTRACT_DIR}")
        return

    if not ZIP_PATH.exists():
        print(f"ZIP topilmadi: {ZIP_PATH}")
        print("ZIP faylni project root ichiga qo'ying:")
        print(str(ZIP_PATH))
        sys.exit(1)

    print(f"ZIP extract qilinyapti: {ZIP_PATH}")
    print(f"Extract folder: {EXTRACT_DIR}")

    with zipfile.ZipFile(ZIP_PATH, "r") as zip_ref:
        zip_ref.extractall(EXTRACT_DIR)

    pdf_count = len(list(EXTRACT_DIR.rglob("*.pdf")))

    if pdf_count == 0:
        print("ZIP extract bo'ldi, lekin ichidan PDF topilmadi.")
        sys.exit(1)

    print(f"Extract yakunlandi. PDF count: {pdf_count}")


def check_server() -> None:
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
    except requests.RequestException as exc:
        print("Server ishlamayapti yoki ulanib bo'lmadi.")
        print(f"URL: {BASE_URL}")
        print(f"Error: {exc}")
        print("Avval alohida terminalda buni ishga tushiring:")
        print("uvicorn main:app --reload")
        sys.exit(1)

    if response.status_code != 200:
        print(f"Server javob berdi, lekin status noto'g'ri: {response.status_code}")
        print(response.text)
        sys.exit(1)

    print("Server ishlayapti:", response.json())


def full_path(relative_path: str) -> Path:
    path = EXTRACT_DIR / relative_path

    if path.exists():
        return path

    matches = list(EXTRACT_DIR.rglob(Path(relative_path).name))

    if len(matches) == 1:
        return matches[0]

    print(f"Fayl topilmadi: {relative_path}")
    print(f"Qidirilgan root: {EXTRACT_DIR}")
    sys.exit(1)


def open_files_for_case(test_case: ApiTestCase) -> tuple[list[tuple[str, tuple[str, Any, str]]], list[Any]]:
    opened_files: list[Any] = []
    files: list[tuple[str, tuple[str, Any, str]]] = []

    main_path = full_path(test_case.main_file)
    main_handle = open(main_path, "rb")
    opened_files.append(main_handle)

    files.append(
        (
            "main_file",
            (
                main_path.name,
                main_handle,
                "application/pdf",
            ),
        )
    )

    for attachment_relative_path in test_case.attachments:
        attachment_path = full_path(attachment_relative_path)
        attachment_handle = open(attachment_path, "rb")
        opened_files.append(attachment_handle)

        files.append(
            (
                "attachments",
                (
                    attachment_path.name,
                    attachment_handle,
                    "application/pdf",
                ),
            )
        )

    return files, opened_files


def close_opened_files(opened_files: list[Any]) -> None:
    for file in opened_files:
        try:
            file.close()
        except Exception:
            pass


def send_request(test_case: ApiTestCase) -> tuple[int, dict[str, Any] | None, str]:
    files, opened_files = open_files_for_case(test_case)

    data = {
        "task_id": test_case.task_id,
    }

    if test_case.attachment_indexes is not None:
        data["attachment_indexes"] = test_case.attachment_indexes

    try:
        response = requests.post(
            ENDPOINT,
            data=data,
            files=files,
            timeout=60,
        )

        try:
            response_json = response.json()
        except ValueError:
            response_json = None

        return response.status_code, response_json, response.text
    finally:
        close_opened_files(opened_files)


def get_nested(data: dict[str, Any], path: list[str], default: Any = None) -> Any:
    current: Any = data

    for key in path:
        if not isinstance(current, dict):
            return default

        current = current.get(key)

        if current is None:
            return default

    return current


def compare_result(test_case: ApiTestCase, response_json: dict[str, Any] | None) -> tuple[bool, list[str]]:
    errors: list[str] = []

    if response_json is None:
        return False, ["Response JSON emas"]

    expected = test_case.expected

    actual_status = response_json.get("status")
    actual_source_type = response_json.get("source_type")
    actual_fio_raw_text = get_nested(response_json, ["fio", "raw_text"])
    actual_attachment_number = get_nested(response_json, ["fio", "attachment_number"])
    actual_match_method = get_nested(response_json, ["resolver", "match_method"])
    actual_fallback_used = get_nested(response_json, ["flags", "fallback_used"])

    if actual_status != expected.status:
        errors.append(f"status: expected={expected.status}, actual={actual_status}")

    if actual_source_type != expected.source_type:
        errors.append(f"source_type: expected={expected.source_type}, actual={actual_source_type}")

    if expected.fio_raw_text is not None and actual_fio_raw_text != expected.fio_raw_text:
        errors.append(f"fio.raw_text: expected={expected.fio_raw_text}, actual={actual_fio_raw_text}")

    if expected.attachment_number is not None and actual_attachment_number != expected.attachment_number:
        errors.append(
            f"fio.attachment_number: expected={expected.attachment_number}, actual={actual_attachment_number}"
        )

    if expected.match_method is not None and actual_match_method != expected.match_method:
        errors.append(f"resolver.match_method: expected={expected.match_method}, actual={actual_match_method}")

    if expected.fallback_used is not None and actual_fallback_used != expected.fallback_used:
        errors.append(f"flags.fallback_used: expected={expected.fallback_used}, actual={actual_fallback_used}")

    return len(errors) == 0, errors


def print_response_summary(response_json: dict[str, Any] | None) -> None:
    if response_json is None:
        print("Response JSON emas")
        return

    summary = {
        "task_id": response_json.get("task_id"),
        "status": response_json.get("status"),
        "source_type": response_json.get("source_type"),
        "confidence": response_json.get("confidence"),
        "fio": response_json.get("fio"),
        "resolver": response_json.get("resolver"),
        "flags": response_json.get("flags"),
        "processing_meta": response_json.get("processing_meta"),
    }

    print(json.dumps(summary, ensure_ascii=False, indent=2))


def print_audit_trail(response_json: dict[str, Any] | None) -> None:
    if response_json is None:
        return

    audit_trail = response_json.get("audit_trail") or []

    print("Audit trail:")

    if not audit_trail:
        print("  audit_trail bo'sh")
        return

    for index, item in enumerate(audit_trail, start=1):
        step = item.get("step")
        result = item.get("result")
        details = item.get("details")
        print(f"  {index}. {step} -> {result}")
        if details:
            print(f"     {json.dumps(details, ensure_ascii=False)}")


def run_one_test(test_case: ApiTestCase) -> bool:
    print_line()
    print(f"TEST: {test_case.task_id}")
    print(f"NOMI: {test_case.name}")
    print(f"MAIN: {test_case.main_file}")
    print(f"ATTACHMENTS: {test_case.attachments}")
    print(f"ATTACHMENT_INDEXES: {test_case.attachment_indexes}")
    print_small_line()

    started_at = time.perf_counter()
    status_code, response_json, response_text = send_request(test_case)
    elapsed_ms = int((time.perf_counter() - started_at) * 1000)

    print(f"HTTP STATUS: {status_code}")
    print(f"REQUEST TIME: {elapsed_ms} ms")

    if status_code != 200:
        print("HTTP ERROR RESPONSE:")
        print(response_text)
        return False

    print_small_line()
    print("Response summary:")
    print_response_summary(response_json)

    print_small_line()
    print_audit_trail(response_json)

    passed, errors = compare_result(test_case, response_json)

    print_small_line()

    if passed:
        print(f"RESULT: PASS ✅ {test_case.task_id}")
        return True

    print(f"RESULT: FAIL ❌ {test_case.task_id}")
    print("Errors:")

    for error in errors:
        print(f"  - {error}")

    print("Full response:")
    print(json.dumps(response_json, ensure_ascii=False, indent=2))

    return False


def run_all_tests() -> None:
    print_line()
    print("AAFEP API REQUESTS TEST START")
    print(f"Endpoint: {ENDPOINT}")
    print_line()

    ensure_zip_extracted()
    check_server()

    passed_count = 0
    failed_count = 0

    for test_case in TEST_CASES:
        try:
            passed = run_one_test(test_case)
        except Exception as exc:
            passed = False
            print(f"RESULT: ERROR ❌ {test_case.task_id}")
            print(f"Exception: {exc}")

        if passed:
            passed_count += 1
        else:
            failed_count += 1

    print_line()
    print("FINAL SUMMARY")
    print(f"PASSED: {passed_count}")
    print(f"FAILED: {failed_count}")
    print(f"TOTAL: {len(TEST_CASES)}")

    if failed_count == 0:
        print("HAMMA API REQUEST TESTLAR PASS ✅")
        sys.exit(0)

    print("BA'ZI API REQUEST TESTLAR FAIL ❌")
    sys.exit(1)


if __name__ == "__main__":
    run_all_tests()