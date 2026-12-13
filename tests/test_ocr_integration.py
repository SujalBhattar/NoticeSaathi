"""Real OCR integration test; CI installs Tesseract and the optional Python packages."""
import unittest
from io import BytesIO

import fitz
from PIL import Image, ImageDraw, ImageFont

from utils.documents import read_pdf


class OcrIntegrationTests(unittest.TestCase):
    def test_image_only_pdf_recovers_text_and_page_marker(self):
        image = Image.new("RGB", (1800, 500), "white")
        draw = ImageDraw.Draw(image)
        try:
            font = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 76
            )
        except OSError:
            font = ImageFont.load_default()
        draw.text((70, 90), "APPLICATION DEADLINE", fill="black", font=font)
        draw.text((70, 230), "15 JANUARY 2027", fill="black", font=font)

        image_bytes = BytesIO()
        image.save(image_bytes, format="PNG")

        pdf = fitz.open()
        page = pdf.new_page(width=612, height=792)
        page.insert_image(page.rect, stream=image_bytes.getvalue())
        pdf_bytes = pdf.tobytes()
        pdf.close()

        result = read_pdf(pdf_bytes)

        self.assertIn("[Page 1]", result["text"])
        self.assertIn("APPLICATION DEADLINE", result["text"].upper())
        self.assertIn("15 JANUARY 2027", result["text"].upper())
        self.assertEqual(result["page_count"], 1)
        self.assertEqual(result["dates"][0]["date"], "2027-01-15")
        self.assertTrue(result["dates"][0]["possibly_deadline"])


if __name__ == "__main__":
    unittest.main()
