from aafep.core.attachment_reference_parser import parse_attachment_reference, ReferenceLanguage


def test_parse_latin_ilova():
    parsed = parse_attachment_reference("Ilova-16", 16)

    assert parsed.attachment_number == 16
    assert parsed.reference_type == "APPENDIX"
    assert parsed.language == ReferenceLanguage.UZ_LATIN
    assert parsed.confidence >= 0.9


def test_parse_russian_prilozhenie():
    parsed = parse_attachment_reference("Приложение №16", 16)

    assert parsed.attachment_number == 16
    assert parsed.language == ReferenceLanguage.RU
    assert parsed.confidence >= 0.9