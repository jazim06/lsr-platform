"""P1-05: the EC rule reads Tamil search periods ("<date> (முதல்) <date> வரை")."""
from datetime import date
from unittest.mock import patch

from app.core.config import settings
from app.services.ai_scrutiny_service import AiScrutinyService, find_ec_period

# Wording of a Tamil online EC (TNREGINET), names removed.
TAMIL_EC = ("1 புத்தகம் மற்றும் அதன் தொடர்புடைய அட்டவணைகளில் 11 ஆண்டுகளுக்கு "
            "01-Jan-2015 (முதல்) 22-Jan-2025 வரை இச்சொத்தைப் பொறுத்து பதிவு செய்திட்ட நடவடிக்கைகள்")


def test_tamil_from_until_period_is_read():
    start, end, quote = find_ec_period(TAMIL_EC)
    assert (start, end) == (date(2015, 1, 1), date(2025, 1, 22))
    assert "வரை" in quote


def test_ocr_garbled_from_word_is_tolerated():
    # Exact Tesseract output on a public sample EC, where "(முதல்)" was unreadable.
    assert find_ec_period("ஆண்டுகளுக்கு\n01-Jan-2015 (0D\n22-Jan-2025 வரை@&\nபதிவு")[:2] == (
        date(2015, 1, 1), date(2025, 1, 22))


def test_tamil_from_without_until():
    assert find_ec_period("01-01-1995 முதல் 31-12-2024")[:2] == (date(1995, 1, 1), date(2024, 12, 31))


def test_bilingual_search_period_still_read():
    assert find_ec_period("Search Period /தேடுதல் காலம்: 22-Jan-2014 - 07-Jan-2026")[:2] == (
        date(2014, 1, 22), date(2026, 1, 7))


def test_single_dates_are_not_a_period():
    assert find_ec_period("சான்று எண்: EC/Online நாள்: 30-Jan-2025") is None
    assert find_ec_period("Executed on 15-03-2019 and registered on 20-04-2020") is None


def test_second_date_is_not_cut_short():
    # The filler must not swallow the first digit of the second date ("22" read as "2").
    assert find_ec_period("01-Jan-2015 (x)22-Jan-2025 வரை")[1] == date(2025, 1, 22)


def test_rule_engine_reads_tamil_ec_and_flags_short_period():
    sale = {"id": "d-sale", "file_name": "sale_deed.pdf", "doc_type": "Sale Deed / Title Deed",
            "doc_date": None, "pages": [{"page_number": 1, "raw_text": "கிரைய ஆவணம்"}]}
    ec = {"id": "d-ec", "file_name": "EC.pdf", "doc_type": "Encumbrance Certificate (EC)", "doc_date": None,
          "pages": [{"page_number": 1, "raw_text": TAMIL_EC}]}
    with patch.object(settings, "GEMINI_API_KEY", ""):
        findings = AiScrutinyService.analyze_case_documents({"boundary_east": ""}, [sale, ec])
    titles = [f["title"] for f in findings if f["title"].startswith("EC ")]
    assert len(titles) == 1
    assert titles[0].startswith("EC Covers Only"), titles
    assert "Could Not Be Read" not in titles[0]
