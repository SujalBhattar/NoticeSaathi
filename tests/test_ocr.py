import unittest
from io import BytesIO
from unittest.mock import patch

from pypdf import PdfWriter

from utils.documents import read_pdf


def blank_pdf(page_count=2):
    writer = PdfWriter()
    for _ in range(page_count):
        writer.add_blank_page(width=612, height=792)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class ScannedPdfFallbackTests(unittest.TestCase):
    @patch("utils.documents._ocr_missing_pages")
    def test_scanned_pages_use_ocr_fallback(self, ocr):
        ocr.return_value = [
            {"page": 1, "text": "NOTICE\nSubmit the form by 15 January 2027."},
            {"page": 2, "text": "Contact the student office."},
        ]

        result = read_pdf(blank_pdf())

        ocr.assert_called_once()
        self.assertIn("[Page 1]", result["text"])
        self.assertIn("Submit the form by 15 January 2027.", result["text"])
        self.assertEqual(result["dates"][0]["date"], "2027-01-15")
        self.assertEqual(result["page_count"], 2)

    @patch("utils.documents._ocr_missing_pages")
    def test_ocr_fallback_preserves_existing_text_pages(self, ocr):
        ocr.return_value = [
            {"page": 1, "text": "Existing selectable text"},
            {"page": 2, "text": "OCR recovered text"},
        ]
        result = read_pdf(blank_pdf())
        self.assertIn("Existing selectable text", result["text"])
        self.assertIn("OCR recovered text", result["text"])


if __name__ == "__main__":
    unittest.main()
