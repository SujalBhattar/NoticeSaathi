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
    """Extract explicit dates with local classifications and concise supporting evidence."""
    found: dict[str, dict[str, Any]] = {}
    range_pattern = re.compile(
        r"(?P<start>\d{1,2})(?:st|nd|rd|th)?\s*(?:-|–|—|to)\s*"
        r"(?P<end>\d{1,2})(?:st|nd|rd|th)?\s+"
        r"(?P<month>[A-Za-z]+)\s+(?P<year>\d{4})",
        re.I,
    )
    cue_patterns = [
        ("correction_deadline", re.compile(
            r"\b(?:correction window|corrections? (?:close|deadline)|"
            r"last date for corrections?)\b", re.I)),
        ("verification_window", re.compile(
            r"\b(?:document )?verification(?: window| period)?\b", re.I)),
        ("opening_date", re.compile(
            r"\b(?:online form|forms?|applications?|registration|portal)\s+"
            r"(?:will be )?(?:available|open|opens|opens? from|start|starts|begin|begins)\b", re.I)),
        ("submission_deadline", re.compile(
            r"\b(?:last date to submit|last date for submission|submission deadline|"
            r"deadline to submit|forms? must be submitted by|submit(?:ted|ting)? by)\b", re.I)),
    ]

    def local_context(source: str, start: int, end: int) -> tuple[str, str]:
        """Return a short evidence excerpt and nearby text used for classification."""
        prefix_start = max(0, start - 100)
        suffix_end = min(len(source), end + 70)
        prefix = source[prefix_start:start]
        near = source[prefix_start:suffix_end]

        # Notice headers often contain a standalone DATE: field. Keep that
        # field intact instead of clipping the beginning of the issuing-office line.
        header_date = re.search(r"\b(?:DATE|DATED)\s*:\s*$", prefix, re.I)
        if header_date:
            return (
                re.sub(r"\s+", " ", source[prefix_start + header_date.start():end]).strip(),
                near,
            )

        # If this is an ordinary sentence, keep the complete sentence. This
        # also prevents a date-only duplicate after a full stop from inheriting
        # evidence from the preceding sentence.
        left = max(source.rfind(mark, 0, start) for mark in ".!?|;")
        right_candidates = [
            position for mark in ".!?|;"
            if (position := source.find(mark, end)) >= 0
        ]
        right = min(right_candidates) if right_candidates else len(source)
        sentence = source[left + 1:right + (1 if right < len(source) else 0)].strip(" |;:-")
        if sentence and len(sentence) <= 190:
            # PDF extraction can omit punctuation between a date row and the
            # next instruction. Do not let that following instruction leak in.
            date_offset = start - (left + 1)
            next_instruction = re.search(
                r"\\b(?:Students|Applicants|Candidates)\\s+(?:must|should|can|are)\\b",
                sentence,
                re.I,
            )
            if next_instruction and next_instruction.start() > date_offset:
                sentence = sentence[:next_instruction.start()].strip(" |;:-")
            next_section = re.search(r"\\b\\d+\\.\\s+(?=[A-Z])", sentence)
            if next_section and next_section.start() > date_offset:
                sentence = sentence[:next_section.start()].strip(" |;:-")
            context_words = re.sub(
                r"\b\d{1,2}(?:st|nd|rd|th)?(?:\s*(?:-|–|—|to)\s*\d{1,2})?\s+"
                r"[A-Za-z\u0900-\u097F\u0980-\u09FF]+\s+\d{4}\b|"
                r"\b[A-Za-z\u0900-\u097F\u0980-\u09FF]+\s+\d{1,2}"
                r"(?:st|nd|rd|th)?,?\s+\d{4}\b|"
                r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
                "", sentence, flags=re.I,
            )
            if re.search(r"[A-Za-z\u0900-\u097F\u0980-\u09FF]", context_words):
                return re.sub(r"\s+", " ", sentence), near
            return "", near

        # Prefer the nearest meaningful activity cue immediately before the date.
        nearest_cue = None
        for classification, pattern in cue_patterns:
            matches = list(pattern.finditer(prefix))
            if matches:
                candidate = matches[-1]
                distance = len(prefix) - candidate.end()
                if distance <= 55 and (
                    nearest_cue is None or candidate.end() > nearest_cue[0]
                ):
                    nearest_cue = (candidate.end(), candidate.start(), classification)

        if nearest_cue:
            excerpt_start = prefix_start + nearest_cue[1]
            excerpt_end = min(len(source), end + 70)
            # Stop at the next activity cue so a flattened table row cannot
            # contaminate this date's evidence with the following row.
            following = []
            tail = source[end:excerpt_end]
            for _, pattern in cue_patterns:
                match = pattern.search(tail)
                if match:
                    following.append(match.start())
            if following:
                excerpt_end = end + min(following)
            excerpt = source[excerpt_start:excerpt_end]
        else:
            # Keep evidence compact even when PDF table extraction flattens cells.
            excerpt_start = max(prefix_start, start - 75)
            excerpt_end = min(suffix_end, end + 55)
            excerpt = source[excerpt_start:excerpt_end]

        # Stop evidence before a following instruction or numbered/lettered
        # section, which PDF extraction can flatten onto the same line.
        boundary_patterns = (
            re.compile(r"\b(?:Students|Applicants|Candidates)\s+(?:must|should|can|are)\b", re.I),
            re.compile(r"\b\d+\.\s+(?=[A-Z])"),
            re.compile(r"\b[A-Z]\.\s+(?=(?:Student|Documents|required|Eligibility|Contact)\b)"),
        )
        for boundary_pattern in boundary_patterns:
            boundary = boundary_pattern.search(excerpt)
            if boundary:
                excerpt = excerpt[:boundary.start()]
        excerpt = re.sub(r"\s+", " ", excerpt).strip(" |;:-")
        # Avoid evidence beginning halfway through a word when the context
        # window starts inside a long header or flattened table row.
        if excerpt and excerpt_start > 0 and excerpt_start < len(source):
            if source[excerpt_start - 1].isalnum() and source[excerpt_start].isalnum():
                next_space = source.find(" ", excerpt_start)
                if next_space >= 0:
                    excerpt = source[next_space + 1:excerpt_end]
                    for boundary_pattern in boundary_patterns:
                        boundary = boundary_pattern.search(excerpt)
                        if boundary:
                            excerpt = excerpt[:boundary.start()]
                    excerpt = re.sub(r"\s+", " ", excerpt).strip(" |;:-")
        if len(excerpt) > 190:
            excerpt = excerpt[:187].rsplit(" ", 1)[0] + "..."
        return excerpt, near

    def add_date(
        date_value: str | None,
        source: str,
        start: int,
        end: int,
        range_start: str | None = None,
        range_end: str | None = None,
    ) -> None:
        if not date_value:
            return
        evidence, near = local_context(source, start, end)
        if not re.search(r"[A-Za-z\u0900-\u097F\u0980-\u09FF]", evidence):
            return

        classification = "date_mention"
        if range_start and range_end:
            classification = "verification_window" if re.search(
                r"\b(?:document )?verification\b", near, re.I
            ) else "date_mention"
        else:
            # The activity cue must be close to and before this specific date.
            prefix = source[max(0, start - 100):start]
            nearest = None
            for candidate_class, pattern in cue_patterns:
                matches = list(pattern.finditer(prefix))
                if matches:
                    match = matches[-1]
                    distance = len(prefix) - match.end()
                    if distance <= 55 and (
                        nearest is None or match.end() > nearest[0]
                    ):
                        nearest = (match.end(), candidate_class)
            if nearest:
                classification = nearest[1]
            else:
                deadline_prefix = source[max(0, start - 100):start]
                deadline_matches = list(DEADLINE_WORDS.finditer(deadline_prefix))
                if deadline_matches and len(deadline_prefix) - deadline_matches[-1].end() <= 55:
                    classification = "possible_deadline"

        is_deadline = classification in {
            "submission_deadline", "correction_deadline", "possible_deadline"
        }
        item = found.setdefault(date_value, {
            "date": date_value,
            "evidence": "",
            "possibly_deadline": False,
            "classification": "date_mention",
            "_evidence_items": [],
        })
        if evidence and evidence not in item["_evidence_items"]:
            item["_evidence_items"].append(evidence)
        if range_start and range_end:
            item["range_start"] = range_start
            item["range_end"] = range_end
        # Prefer a specific activity classification over a generic mention.
        priority = {
            "date_mention": 0, "opening_date": 1, "verification_window": 2,
            "possible_deadline": 3, "submission_deadline": 4, "correction_deadline": 5,
        }
        if priority.get(classification, 0) > priority.get(item["classification"], 0):
            item["classification"] = classification
        item["possibly_deadline"] = item["possibly_deadline"] or is_deadline

    # Keep page boundaries, but join line wraps within each page.
    page_blocks = re.split(r"(?m)^\[Page\s+\d+\]\s*", text)
    for block in page_blocks:
        source = re.sub(r"\s+", " ", block).strip()
        if not source:
            continue

        matches: list[tuple[int, int, str, str | None, str | None]] = []
        occupied: list[tuple[int, int]] = []
        for match in range_pattern.finditer(source):
            try:
                month = next(
                    value for key, value in MONTHS.items()
                    if match.group("month").lower().startswith(key)
                )
                year = int(match.group("year"))
                first = _make_date(year, month, int(match.group("start")))
                last = _make_date(year, month, int(match.group("end")))
                if first and last:
                    matches.append((match.start(), match.end(), first, first, last))
                    matches.append((match.start(), match.end(), last, first, last))
                    occupied.append((match.start(), match.end()))
            except (ValueError, StopIteration):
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
                        month = next(v for k, v in MONTHS.items() if month_name.lower().startswith(k))
                        date_value = _make_date(int(year), month, int(day))
                    else:
                        month_name, day, year = groups
                        month = next(v for k, v in MONTHS.items() if month_name.lower().startswith(k))
                        date_value = _make_date(int(year), month, int(day))
                except (ValueError, StopIteration):
                    date_value = None
                if date_value:
                    matches.append((match.start(), match.end(), date_value, None, None))

        # Process occurrences in document order; duplicate dates merge their evidence.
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
