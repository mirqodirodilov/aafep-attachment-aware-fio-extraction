# Attachment reference patterns: Ilova-16, 16-ilova, Приложение 16, etc.

ATTACHMENT_REFERENCE_PATTERNS = [
    # Uzbek Latin: Ilova-16, Ilova 16, ILOVA №16
    r"\b(?:Ilova|ILOVA|ilova)\s*[№#\-–—_:]*\s*(\d{1,3})\b",

    # Uzbek Latin reversed: 16-ilova
    r"\b(\d{1,3})\s*[\-–—_]*\s*(?:Ilova|ILOVA|ilova)\b",

    # Uzbek Cyrillic: Илова-16
    r"\b(?:Илова|ИЛОВА|илова)\s*[№#\-–—_:]*\s*(\d{1,3})\b",

    # Uzbek Cyrillic reversed: 16-Илова
    r"\b(\d{1,3})\s*[\-–—_]*\s*(?:Илова|ИЛОВА|илова)\b",

    # Russian: Приложение 16, Прил. 16
    r"\b(?:Приложение|ПРИЛОЖЕНИЕ|приложение|Прил\.?|прил\.?)\s*[№#\-–—_:]*\s*(\d{1,3})\b",

    # English fallback: Appendix 16, Attachment 16
    r"\b(?:Appendix|appendix|Attachment|attachment|App\.?|Att\.?)\s*[№#\-–—_:]*\s*(\d{1,3})\b",
]


FIO_LABELS = [
    # Uzbek Latin
    "F.I.Sh.",
    "F.I.SH.",
    "FISh",
    "FISH",
    "FIO",
    "Ism familiya",
    "Ism-familiya",
    "Familiya ismi",
    "To'liq ismi",
    "To‘liq ismi",
    "Ariza beruvchi",
    "Javobgar",
    "Da'vogar",
    "Da’vogar",

    # Uzbek Cyrillic
    "Ф.И.Ш.",
    "ФИШ",
    "Исм фамилия",
    "Ариза берувчи",
    "Жавобгар",
    "Даъвогар",

    # Russian
    "Ф.И.О.",
    "ФИО",
    "Фамилия Имя Отчество",
    "Фамилия",
    "Заявитель",
    "Ответчик",
    "Истец",
]


# Full Latin FIO:
# Karimov Jasur Abdullayevich
# Karimov Jasur Akmalovich
# Aliyev Sardor Akmal o‘g‘li
FIO_FULL_LATIN_PATTERN = (
    r"\b([A-Z][a-zA-Z'’`\-]{2,30})\s+"
    r"([A-Z][a-zA-Z'’`\-]{2,30})\s+"
    r"([A-Z][a-zA-Z'’`\-]{2,35}"
    r"(?:ovich|evich|ovna|evna|o‘g‘li|o'g'li|qizi)?)"
    r"(?=\s|$|[.,;:])"
)


# Full Cyrillic FIO:
# Каримов Жасур Абдуллаевич
# Тошматов Али Абдурахмонович
FIO_FULL_CYRILLIC_PATTERN = (
    r"\b([А-ЯЁЎҚҒҲ][А-Яа-яЁёЎўҚқҒғҲҳ'’`\-]{2,30})\s+"
    r"([А-ЯЁЎҚҒҲ][А-Яа-яЁёЎўҚқҒғҲҳ'’`\-]{2,30})\s+"
    r"([А-ЯЁЎҚҒҲ][А-Яа-яЁёЎўҚқҒғҲҳ'’`\-]{2,35}"
    r"(?:ович|евич|овна|евна|ўғли|угли|қизи)?)"
    r"(?=\s|$|[.,;:])"
)


# Initials Latin:
# Karimov J.A.
# Aliyev S.A.
# Karimov J. A.
FIO_INITIALS_LATIN_PATTERN = (
    r"\b([A-Z][a-zA-Z'’`\-]{2,30})\s+"
    r"([A-Z])\.\s*([A-Z])\."
    r"(?=\s|$|[.,;:])"
)


# Initials Cyrillic:
# Каримов Ж.А.
# Алиев С.А.
# Каримов Ж. А.
FIO_INITIALS_CYRILLIC_PATTERN = (
    r"\b([А-ЯЁЎҚҒҲ][А-Яа-яЁёЎўҚқҒғҲҳ'’`\-]{2,30})\s+"
    r"([А-ЯЁЎҚҒҲ])\.\s*([А-ЯЁЎҚҒҲ])\."
    r"(?=\s|$|[.,;:])"
)