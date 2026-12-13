"""PDF ingestion and deterministic notice-date extraction."""
from __future__ import annotations

import hashlib
import os
import re
from datetime import date, datetime
from io import BytesIO
from typing import Any

from pypdf import PdfReader

def _positive_env_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError:
        value = default
    return max(minimum, min(value, maximum))


MAX_PDF_BYTES = _positive_env_int("NOTICE_MAX_PDF_MB", 20, 1, 100) * 1024 * 1024
MAX_OCR_PAGES = _positive_env_int("NOTICE_OCR_MAX_PAGES", 40, 1, 100)


MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
    "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
    "जनवरी": 1, "फरवरी": 2, "फ़रवरी": 2, "मार्च": 3, "अप्रैल": 4, "मई": 5,
    "जून": 6, "जुलाई": 7, "अगस्त": 8, "सितंबर": 9, "सितम्बर": 9,
    "अक्टूबर": 10, "नवंबर": 11, "नवम्बर": 11, "दिसंबर": 12, "दिसम्बर": 12,
    "জানুয়ারি": 1, "জানুয়ারি": 1, "ফেব্রুয়ারি": 2, "ফেব্রুয়ারি": 2,
    "মার্চ": 3, "এপ্রিল": 4, "মে": 5, "জুন": 6, "জুলাই": 7, "আগস্ট": 8,
    "সেপ্টেম্বর": 9, "অক্টোবর": 10, "নভেম্বর": 11, "ডিসেম্বর": 12,
}
DATE_PATTERNS = [
    re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b"),
    re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z\u0900-\u097F\u0980-\u09FF]+)\s+(\d{4})\b", re.I),
    re.compile(r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.I),
]
# Deliberately conservative: generic words such as "application" or "submit"
# are not enough to turn an unrelated date into a deadline.
DEADLINE_WORDS = re.compile(
    r"\b(?:deadline|last date|closing date|due date|applications? close|"
    r"registration closes|on or before)\b|"
    r"\b(?:submit|submission|apply|application|register).{0,60}"
    r"\b(?:by|before|on or before)\b|"
    r"\b(?:by|before)\s+(?:the\s+)?(?:deadline|closing date)\b|"
    r"अंतिम तिथि|आखिरी तारीख|अंतिम तारीख|जमा करने की अंतिम|"
    r"আবেদনের শেষ|শেষ তারিখ|জমা দেওয়ার শেষ|জমা দেওয়ার শেষ",
    re.I,
)


def _make_date(year: int, month: int, day: int) -> str | None:
    if year < 100:
        year += 2000 if year < 70 else 1900
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return None


def extract_dates(text: str) -> list[dict[str, Any]]:
    """Find explicit dates, preserve date ranges, and retain complete distinct evidence."""
    found: dict[str, dict[str, Any]] = {}
    range_pattern = re.compile(
        r"(?P<start>\\d{1,2})(?:st|nd|rd|th)?\\s*(?:-|–|—|to)\\s*"
        r"(?P<end>\\d{1,2})(?:st|nd|rd|th)?\\s+"
        r"(?P<month>[A-Za-z]+)\\s+(?P<year>\\d{4})",
        re.I,
    )

    def add_date(date_value: str | None, sentence: str, range_start: str | None = None,
                 range_end: str | None = None) -> None:
        if not date_value:
            return
        # Ignore isolated date-only fragments; they add no evidence beyond a full sentence.
        evidence_text = re.sub(
            r"\\b\\d{1,2}(?:st|nd|rd|th)?\\s+[A-Za-z]+\\s+\\d{4}\\b|"
            r"\\b[A-Za-z]+\\s+\\d{1,2}(?:st|nd|rd|th)?,?\\s+\\d{4}\\b|"
            r"\\b\\d{1,2}[/-]\\d{1,2}[/-]\\d{2,4}\\b",
            "", sentence, flags=re.I,
        )
        if not re.search(r"[A-Za-z\\u0900-\\u097F\\u0980-\\u09FF]", evidence_text):
            return
        item = found.setdefault(date_value, {
            "date": date_value,
            "evidence": "",
            "possibly_deadline": False,
            "classification": "date_mention",
            "_evidence_items": [],
        })
        if sentence not in item["_evidence_items"]:
            item["_evidence_items"].append(sentence)
        if range_start and range_end:
            item["range_start"] = range_start
            item["range_end"] = range_end
        if DEADLINE_WORDS.search(sentence):
            item["possibly_deadline"] = True
            item["classification"] = "possible_deadline"

    # Process each page separately, joining PDF line wraps before sentence splitting.
    page_blocks = re.split(r"(?m)^\\[Page\\s+\\d+\\]\\s*", text)
    for block in page_blocks:
        normalized = " ".join(block.split())
        if not normalized:
            continue
        sentences = re.split(r"(?<=[.!?])\\s+", normalized)
        for sentence in sentences:
            sentence = sentence.strip(" -•")
            if not sentence:
                continue

            range_match = range_pattern.search(sentence)
            if range_match:
                try:
                    month = next(
                        value for key, value in MONTHS.items()
                        if range_match.group("month").lower().startswith(key)
                    )
                    year = int(range_match.group("year"))
                    first = _make_date(year, month, int(range_match.group("start")))
                    last = _make_date(year, month, int(range_match.group("end")))
                    if first and last:
                        add_date(first, sentence, first, last)
                        add_date(last, sentence, first, last)
                except (ValueError, StopIteration):
                    pass

            # Extract ordinary dates too, while avoiding endpoints already handled as a range.
            for index, pattern in enumerate(DATE_PATTERNS):
                for candidate in pattern.finditer(sentence):
                    if range_match and range_match.start() <= candidate.start() < range_match.end():
                        continue
                    groups = candidate.groups()
                    try:
                        if index == 0:
                            first, second, year = map(int, groups)
                            date_value = _make_date(year, second, first)
                        elif index == 1:
                            day, month_name, year = groups
                            month = next(v for k, v in MONTHS.items() if month_name.lower().startswith(k))
                            date_value = _make_date(int(year), month, int(day))
                        else:
                            month_name, day, year = groups
                            month = next(v for k, v in MONTHS.items() if month_name.lower().startswith(k))
                            date_value = _make_date(int(year), month, int(day))
                    except (ValueError, StopIteration):
                        date_value = None
                    add_date(date_value, sentence)

    results = []
    for item in found.values():
        item["evidence"] = " | ".join(item.pop("_evidence_items"))
        results.append(item)
    return sorted(results, key=lambda item: item["date"])

def validate_task_evidence(evidence: str, source_text: str) -> bool:
    """Require an exact quoted excerpt and a page marker that exists in the source."""
    if not isinstance(evidence, str) or not evidence.strip() or not isinstance(source_text, str):
        return False
    marker = re.search(r"\[Page\s+(\d+)\]", evidence, re.I)
    if not marker:
        return False
    page_number = marker.group(1)
    page_match = re.search(
        rf"(?ms)^\[Page\s+{re.escape(page_number)}\]\s*\n?(.*?)(?=^\[Page\s+\d+\]\s*$|\Z)",
        source_text,
    )
    if not page_match:
        return False
    quote = re.sub(r"\[Page\s+\d+\]", "", evidence, flags=re.I).strip()
    normalize = lambda value: " ".join(value.casefold().split())
    return bool(quote) and normalize(quote) in normalize(page_match.group(1))

def validate_deadline_evidence(due_date: str, evidence: str, source_text: str) -> bool:
    """Accept a date only when exact cited evidence identifies it as a deadline."""
    if not isinstance(due_date, str) or not due_date.strip():
        return False
    try:
        date.fromisoformat(due_date)
    except ValueError:
        return False
    if not validate_task_evidence(evidence, source_text):
        return False
    return any(
        item["date"] == due_date and item["possibly_deadline"]
        for item in extract_dates(evidence)
    )

def _ocr_missing_pages(file_bytes: bytes, pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """OCR pages without selectable text using optional PyMuPDF + Tesseract dependencies."""
    missing = [item for item in pages if not item["text"]]
    if not missing:
        return pages
    if len(missing) > MAX_OCR_PAGES:
        raise ValueError(
            f"This PDF has {len(missing)} scanned pages, above the OCR limit of "
            f"{MAX_OCR_PAGES}. Split the PDF into smaller parts or increase "
            "NOTICE_OCR_MAX_PAGES after considering the extra processing time."
        )

    try:
        import fitz
        import pytesseract
        from PIL import Image
    except ImportError as exc:
        raise ValueError(
            "This PDF contains scanned pages. Install OCR support with "
            "'python -m pip install -r requirements-ocr.txt' and install the Tesseract "
            "OCR application. Then restart NoticeSaathi."
        ) from exc

    try:
        pytesseract.get_tesseract_version()
    except Exception as exc:
        raise ValueError(
            "OCR support is installed, but the Tesseract application was not found. "
            "Install Tesseract OCR and make sure tesseract.exe is on PATH."
        ) from exc

    language = os.getenv("NOTICE_OCR_LANG", "eng")
    document = fitz.open(stream=file_bytes, filetype="pdf")
    try:
        for item in missing:
            page = document.load_page(item["page"] - 1)
            pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            image = Image.open(BytesIO(pixmap.tobytes("png")))
            item["text"] = pytesseract.image_to_string(image, lang=language).strip()
    except Exception as exc:
        raise ValueError(
            f"OCR could not read page {item['page']}. Check the scan quality and "
            f"installed language data ({language}). Details: {exc}"
        ) from exc
    finally:
        document.close()
    return pages


def read_pdf(file_bytes: bytes) -> dict[str, Any]:
    if not isinstance(file_bytes, bytes) or not file_bytes:
        raise ValueError("The uploaded file is empty or could not be read.")
    if len(file_bytes) > MAX_PDF_BYTES:
        limit_mb = MAX_PDF_BYTES // (1024 * 1024)
        raise ValueError(
            f"This PDF is larger than the {limit_mb} MB upload-processing limit. "
            "Compress it or split it into smaller files and try again."
        )
    reader = PdfReader(BytesIO(file_bytes))
    if reader.is_encrypted:
        raise ValueError("This PDF is password-protected. Upload an unlocked copy.")
    pages = []
    for number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        pages.append({"page": number, "text": text})
    if any(not item["text"] for item in pages):
        pages = _ocr_missing_pages(file_bytes, pages)
    full_text = "\n\n".join(f"[Page {p['page']}]\n{p['text']}" for p in pages if p["text"]).strip()
    if not full_text:
        raise ValueError(
            "No readable text was found, even after OCR. Check that the PDF pages "
            "are clear and that the required OCR language data is installed."
        )
    return {
        "text": full_text,
        "pages": pages,
        "page_count": len(reader.pages),
        "sha256": hashlib.sha256(file_bytes).hexdigest(),
        "dates": extract_dates(full_text),
    }
