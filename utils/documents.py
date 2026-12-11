"""PDF ingestion and deterministic notice-date extraction."""
from __future__ import annotations

import hashlib
import re
from datetime import date, datetime
from io import BytesIO
from typing import Any

from pypdf import PdfReader

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10,
    "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
DATE_PATTERNS = [
    re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b"),
    re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{4})\b", re.I),
    re.compile(r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.I),
]
DEADLINE_WORDS = re.compile(
    r"deadline|last date|submit|submission|apply|application|on or before|"
    r"by\s+\d|before\s+\d| परीक्षा|अंतिम तिथि|জমা|শেষ তারিখ",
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
    """Find explicit calendar dates and retain their original sentence as evidence."""
    found: dict[tuple[str, str], dict[str, Any]] = {}
    for match in re.finditer(r"[^\n.!?]*?(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+\s+\d{4}|[A-Za-z]+\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4})[^\n.!?]*", text):
        sentence = " ".join(match.group(0).split()).strip(" -•")
        if not sentence:
            continue
        date_value = None
        for index, pattern in enumerate(DATE_PATTERNS):
            candidate = pattern.search(sentence)
            if not candidate:
                continue
            groups = candidate.groups()
            try:
                if index == 0:
                    first, second, year = map(int, groups)
                    # Numeric dates are ambiguous internationally. Preserve both possibilities
                    # only when they differ; ISO interpretation is not silently assumed.
                    date_value = _make_date(year, second, first) if first > 12 else _make_date(year, first, second)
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
                break
        if not date_value:
            continue
        key = (date_value, sentence)
        found[key] = {
            "date": date_value,
            "evidence": sentence[:500],
            "possibly_deadline": bool(DEADLINE_WORDS.search(sentence)),
        }
    return sorted(found.values(), key=lambda item: item["date"])


def read_pdf(file_bytes: bytes) -> dict[str, Any]:
    reader = PdfReader(BytesIO(file_bytes))
    if reader.is_encrypted:
        raise ValueError("This PDF is password-protected. Upload an unlocked copy.")
    pages = []
    for number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        pages.append({"page": number, "text": text})
    full_text = "\n\n".join(f"[Page {p['page']}]\n{p['text']}" for p in pages if p["text"]).strip()
    if not full_text:
        raise ValueError("No selectable text was found. This looks like a scanned PDF; OCR is not enabled in this build.")
    return {
        "text": full_text,
        "pages": pages,
        "page_count": len(reader.pages),
        "sha256": hashlib.sha256(file_bytes).hexdigest(),
        "dates": extract_dates(full_text),
    }
