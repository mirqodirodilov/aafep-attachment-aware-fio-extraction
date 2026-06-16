import re

CYRILLIC_RE = re.compile(r"[А-Яа-яЁёЎўҚқҒғҲҳ]")


def normalize_spaces(text: str) -> str:
    text = text.replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def normalize_for_search(text: str) -> str:
    text = normalize_spaces(text)
    text = text.replace("–", "-").replace("—", "-")
    text = text.replace("№", "№ ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def detect_script(text: str) -> str:
    if not text:
        return "UNKNOWN"

    has_cyrillic = bool(CYRILLIC_RE.search(text))
    has_latin = bool(re.search(r"[A-Za-z]", text))

    if has_cyrillic and has_latin:
        return "MIXED"

    if has_cyrillic:
        return "CYRILLIC"

    if has_latin:
        return "LATIN"

    return "UNKNOWN"


def normalize_fio(value: str) -> str:
    value = normalize_for_search(value)
    value = value.strip(" .,:;|")
    return value.upper()