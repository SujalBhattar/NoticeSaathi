import unittest

from utils.documents import extract_dates


class DateExtractionTests(unittest.TestCase):
    def test_indian_numeric_date_uses_day_month_year(self):
        dates = extract_dates("Applications close on 03/04/2027. Submit before the deadline.")
        self.assertEqual(dates[0]["date"], "2027-04-03")

    def test_month_name_date(self):
        dates = extract_dates("The examination will be held on 12 December 2026.")
        self.assertEqual(dates[0]["date"], "2026-12-12")

    def test_deadline_language_is_flagged(self):
        dates = extract_dates("The last date to submit the form is 15/01/2027.")
        self.assertTrue(dates[0]["possibly_deadline"])


    def test_hindi_month_name_date(self):
        dates = extract_dates("आवेदन की अंतिम तिथि 15 जनवरी 2027 है।")
        self.assertEqual(dates[0]["date"], "2027-01-15")
        self.assertTrue(dates[0]["possibly_deadline"])

    def test_bengali_month_name_date_and_digits(self):
        dates = extract_dates("আবেদনের শেষ তারিখ ১৫ জানুয়ারি ২০২৭।")
        self.assertEqual(dates[0]["date"], "2027-01-15")
        self.assertTrue(dates[0]["possibly_deadline"])

    def test_invalid_calendar_date_is_ignored(self):
        self.assertEqual(extract_dates("The deadline is 32/13/2027."), [])

    def test_no_date_returns_empty_list(self):
        self.assertEqual(extract_dates("Please contact the office for more details."), [])


if __name__ == "__main__":
    unittest.main()
