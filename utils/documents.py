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
    """Extract explicit dates, classify the nearest activity, and retain focused evidence."""
    found: dict[str, dict[str, Any]] = {}

    # Activity labels are deliberately specific so one table row cannot classify
    # the date in the row above or below it.
    cue_patterns = [
        ("correction_deadline", re.compile(
            r"\b(?:correction window closes?|corrections? deadline|last date for corrections?)\b", re.I)),
        ("registration_deadline", re.compile(
            r"\b(?:last date for registration|registration deadline|registration closes|registration ends)\b", re.I)),
        ("abstract_submission_deadline", re.compile(
            r"\b(?:project )?abstracts? (?:submission deadline|must be submitted|submission|due)|"
            r"\bsubmit(?:ting)? (?:the )?(?:project )?abstracts?\b", re.I)),
        ("equipment_deadline", re.compile(
            r"\b(?:equipment|special equipment|electrical connections?).{0,65}\b(?:requirements?|needs?)\b|"
            r"\b(?:requirements?|needs?).{0,65}\b(?:equipment|electrical connections?)\b", re.I)),
        ("submission_deadline", re.compile(
            r"\b(?:last date to submit|last date for submission|submission deadline|"
            r"deadline to submit|forms? must be submitted by|submit(?:ted|ting)? by)\b", re.I)),
        ("opening_date", re.compile(
            r"\b(?:registration|online form|forms?|applications?|portal)\s+"
            r"(?:will be )?(?:available|open|opens|starts?|begins?)\b", re.I)),
        ("verification_window", re.compile(
            r"\b(?:document )?verification(?: window| period)?\b", re.I)),
        ("announcement_date", re.compile(
            r"\b(?:shortlisted teams?|results?|selected candidates?)\s+(?:announcement|announced| ಪ್ರಕಟ)", re.I)),
        ("setup_date", re.compile(r"\b(?:project )?(?:setup|set-up)(?: and inspection)?\b", re.I)),
        ("prize_distribution", re.compile(r"\bprize distribution\b", re.I)),
        ("event_period", re.compile(
            r"\b(?:expo|exhibition|event|festival|programme|program)\b.{0,70}\b"
            r"(?:from|between|will take place|will be held|runs?)\b|"
            r"\b(?:from|between)\b.{0,50}\b(?:expo|exhibition|event)\b", re.I)),
    ]

    priority = {
        "date_mention": 0, "event_date": 1, "event_period": 2,
        "setup_date": 3, "announcement_date": 3, "verification_window": 3,
        "opening_date": 4, "prize_distribution": 4,
        "equipment_deadline": 6, "abstract_submission_deadline": 6,
        "registration_deadline": 6, "submission_deadline": 6,
        "possible_deadline": 5, "correction_deadline": 7,
    }
    deadline_classes = {
        "registration_deadline", "abstract_submission_deadline",
        "equipment_deadline", "submission_deadline", "correction_deadline",
        "possible_deadline",
    }

    range_patterns = [
        # 18–20 January 2027
        re.compile(
            r"(?P<start>\d{1,2})(?:st|nd|rd|th)?\s*(?:-|–|—|to)\s*"
            r"(?P<end>\d{1,2})(?:st|nd|rd|th)?\s+"
            r"(?P<month>[A-Za-z]+)\s+(?P<year>\d{4})", re.I),
        # 18 January 2027 to 20 January 2027
        re.compile(
            r"(?P<start>\d{1,2})(?:st|nd|rd|th)?\s+"
            r"(?P<month1>[A-Za-z]+)\s+(?P<year1>\d{4})\s+"
            r"(?:-|–|—|to)\s*(?P<end>\d{1,2})(?:st|nd|rd|th)?\s+"
            r"(?P<month2>[A-Za-z]+)\s+(?P<year2>\d{4})", re.I),
        # 18 January to 20 January 2027
        re.compile(
            r"(?P<start>\d{1,2})(?:st|nd|rd|th)?\s+"
            r"(?P<month1>[A-Za-z]+)\s+(?:-|–|—|to)\s*"
            r"(?P<end>\d{1,2})(?:st|nd|rd|th)?\s+"
            r"(?P<month2>[A-Za-z]+)\s+(?P<year2>\d{4})", re.I),
    ]

    def month_number(name: str) -> int | None:
        return next((value for key, value in MONTHS.items()
                     if name.lower().startswith(key)), None)

    def cue_for(source: str, start: int) -> tuple[str, int] | None:
        prefix_start = max(0, start - 150)
        prefix = source[prefix_start:start]
        candidates = []
        for classification, pattern in cue_patterns:
            for match in pattern.finditer(prefix):
                # A table row's label should be reasonably close to its date.
                if len(prefix) - match.end() <= 115:
                    candidates.append((match.end(), classification, match.start()))
        if not candidates:
            return None
        _, classification, cue_start = max(candidates, key=lambda item: item[0])
        return classification, prefix_start + cue_start

    def evidence_for(source: str, start: int, end: int) -> str:
        cue = cue_for(source, start)
        if cue:
            _, excerpt_start = cue
        else:
            # Fall back to the current sentence, not a large arbitrary window.
            left = max(source.rfind(mark, 0, start) for mark in ".!?;")
            excerpt_start = left + 1
            if excerpt_start < start - 150:
                excerpt_start = max(0, start - 75)

        # Stop at the next recognized activity label, preventing flattened table
        # rows from leaking into one another.
        next_positions = []
        for _, pattern in cue_patterns:
            match = pattern.search(source, end)
            if match:
                next_positions.append(match.start())
        excerpt_end = min(next_positions) if next_positions else min(len(source), end + 95)

        # Keep a short time/qualifier after the date but never swallow another row.
        excerpt = source[excerpt_start:excerpt_end].strip(" |;:-")
        if len(excerpt) > 190:
            excerpt = excerpt[:187].rsplit(" ", 1)[0] + "..."
        return re.sub(r"\s+", " ", excerpt).strip()

    def classify(source: str, start: int, range_match: bool = False) -> str:
        cue = cue_for(source, start)
        if cue:
            return cue[0]
        tail = source[start:min(len(source), start + 85)]
        if re.match(r"\s*:\s*(?:technology|robotics|social|software|hardware)\b", tail, re.I):
            return "event_date"
        prefix = source[max(0, start - 100):start]
        if DEADLINE_WORDS.search(prefix):
            return "possible_deadline"
        return "date_mention"

    def add_date(date_value: str | None, source: str, start: int, end: int,
                 range_start: str | None = None, range_end: str | None = None) -> None:
        if not date_value:
            return
        evidence = evidence_for(source, start, end)
        if not evidence or not re.search(r"[A-Za-z\u0900-\u097F\u0980-\u09FF]", evidence):
            return
        classification = classify(source, start, bool(range_start and range_end))
        item = found.setdefault(date_value, {
            "date": date_value, "evidence": "", "possibly_deadline": False,
            "classification": "date_mention", "_evidence_items": [],
        })
        if evidence not in item["_evidence_items"]:
            item["_evidence_items"].append(evidence)
        if range_start and range_end and range_end >= range_start:
            item["range_start"] = range_start
            item["range_end"] = range_end
            if classification == "date_mention":
                classification = "event_period"
        if priority.get(classification, 0) > priority.get(item["classification"], 0):
            item["classification"] = classification
        item["possibly_deadline"] = item["possibly_deadline"] or classification in deadline_classes

    # Preserve page boundaries and normalize line wraps within each page.
    page_blocks = re.split(r"(?m)^\[Page\s+\d+\]\s*", text)
    for block in page_blocks:
        source = re.sub(r"\s+", " ", block).strip()
        if not source:
            continue
        matches: list[tuple[int, int, str, str | None, str | None]] = []
        occupied: list[tuple[int, int]] = []

        for pattern in range_patterns:
            for match in pattern.finditer(source):
                try:
                    if "month" in match.groupdict():
                        month = month_number(match.group("month"))
                        year = int(match.group("year"))
                        first = _make_date(year, month, int(match.group("start"))) if month else None
                        last = _make_date(year, month, int(match.group("end"))) if month else None
                    else:
                        month1 = month_number(match.group("month1"))
                        month2 = month_number(match.group("month2"))
                        year1 = int(match.groupdict().get("year1") or match.group("year2"))
                        year2 = int(match.groupdict().get("year2") or year1)
                        first = _make_date(year1, month1, int(match.group("start"))) if month1 else None
                        last = _make_date(year2, month2, int(match.group("end"))) if month2 else None
                    if first and last and last >= first:
                        matches.append((match.start(), match.end(), first, first, last))
                        matches.append((match.start(), match.end(), last, first, last))
                        occupied.append((match.start(), match.end()))
                except (ValueError, TypeError):
                    continue

        for index, pattern in enumerate(DATE_PATTERNS):
            for match in pattern.finditer(source):
                if any(left <= match.start() < right for left, right in occupied):
                    continue
                groups = match.groups()
                try:
                    if index == 0:
                        day, month, year = map(int, groups)
                        date_value = _make_date(year, month, day)
                    elif index == 1:
                        day, month_name, year = groups
                        month = month_number(month_name)
                        date_value = _make_date(int(year), month, int(day)) if month else None
                    else:
                        month_name, day, year = groups
                        month = month_number(month_name)
                        date_value = _make_date(int(year), month, int(day)) if month else None
                except (ValueError, TypeError):
                    date_value = None
                if date_value:
                    matches.append((match.start(), match.end(), date_value, None, None))

        for start, end, date_value, range_start, range_end in sorted(matches):
            add_date(date_value, source, start, end, range_start, range_end)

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
