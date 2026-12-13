import unittest

from utils.documents import extract_dates


class DateExtractionTests(unittest.TestCase):

    def test_repeated_date_is_deduplicated_and_evidence_is_preserved(self):
        dates = extract_dates(
            "The form opens on 15 December 2026. "
            "The portal will be available from 15 December 2026."
        )
        self.assertEqual(len(dates), 1)
        self.assertEqual(dates[0]["date"], "2026-12-15")
        self.assertIn("The form opens on 15 December 2026", dates[0]["evidence"])
        self.assertIn("The portal will be available from 15 December 2026", dates[0]["evidence"])

    def test_duplicate_date_is_deadline_if_any_matching_mention_is_explicit_deadline(self):
        dates = extract_dates(
            "The examination is scheduled for 22 December 2026. "
            "The last date to submit the form is 22 December 2026."
        )
        self.assertEqual(len(dates), 1)
        self.assertTrue(dates[0]["possibly_deadline"])
        self.assertEqual(dates[0]["classification"], "submission_deadline")

    def test_same_date_repeated_in_identical_sentence_is_not_repeated_in_evidence(self):
        sentence = "The form opens on 15 December 2026."
        dates = extract_dates(sentence + " " + sentence)
        self.assertEqual(len(dates), 1)
        self.assertEqual(dates[0]["evidence"].count(sentence.rstrip(".")), 1)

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


    def test_ordinary_english_date_is_not_a_deadline(self):
        dates = extract_dates("The orientation programme will begin on 15 January 2027.")
        self.assertFalse(dates[0]["possibly_deadline"])
        self.assertEqual(dates[0]["classification"], "date_mention")

    def test_application_opening_date_is_not_a_deadline(self):
        dates = extract_dates("Applications open on 15 January 2027.")
        self.assertFalse(dates[0]["possibly_deadline"])

    def test_explicit_closing_phrase_is_a_deadline_candidate(self):
        dates = extract_dates("Applications close on 15 January 2027.")
        self.assertTrue(dates[0]["possibly_deadline"])
        self.assertEqual(dates[0]["classification"], "possible_deadline")

    def test_hindi_ordinary_date_is_not_a_deadline(self):
        dates = extract_dates("ओरिएंटेशन कार्यक्रम 15 जनवरी 2027 को शुरू होगा।")
        self.assertFalse(dates[0]["possibly_deadline"])

    def test_bengali_ordinary_date_is_not_a_deadline(self):
        dates = extract_dates("ওরিয়েন্টেশন অনুষ্ঠান ১৫ জানুয়ারি ২০২৭ তারিখে শুরু হবে।")
        self.assertFalse(dates[0]["possibly_deadline"])

    def test_bengali_last_date_remains_a_deadline_candidate(self):
        dates = extract_dates("আবেদনের শেষ তারিখ ১৫ জানুয়ারি ২০২৭।")
        self.assertTrue(dates[0]["possibly_deadline"])

    def test_task_evidence_requires_exact_quote_on_cited_page(self):
        from utils.documents import validate_task_evidence

        source = "[Page 1]\\nStudents must submit the signed form to the office."
        self.assertTrue(validate_task_evidence(
            "Students must submit the signed form to the office. [Page 1]", source
        ))

    def test_task_evidence_rejects_invented_or_wrong_page_quotes(self):
        from utils.documents import validate_task_evidence

        source = "[Page 1]\\nStudents must submit the signed form to the office."
        self.assertFalse(validate_task_evidence(
            "Students must submit the fee by Friday. [Page 1]", source
        ))
        self.assertFalse(validate_task_evidence(
            "Students must submit the signed form to the office. [Page 2]", source
        ))

    def test_task_evidence_requires_page_marker(self):
        from utils.documents import validate_task_evidence

        source = "[Page 1]\\nStudents must submit the signed form to the office."
        self.assertFalse(validate_task_evidence(
            "Students must submit the signed form to the office.", source
        ))

    def test_due_date_requires_explicit_deadline_evidence_and_valid_page(self):
        from utils.documents import validate_deadline_evidence

        source = "[Page 1]\\nThe last date to submit the form is 15 January 2027."
        self.assertTrue(validate_deadline_evidence(
            "2027-01-15",
            "The last date to submit the form is 15 January 2027. [Page 1]",
            source,
        ))

    def test_event_date_cannot_be_used_as_task_deadline(self):
        from utils.documents import validate_deadline_evidence

        source = "[Page 2]\\nThe examination will be held on 15 January 2027."
        self.assertFalse(validate_deadline_evidence(
            "2027-01-15",
            "The examination will be held on 15 January 2027. [Page 2]",
            source,
        ))

    def test_deadline_evidence_must_reference_a_real_page(self):
        from utils.documents import validate_deadline_evidence

        source = "[Page 1]\\nThe last date to submit the form is 15 January 2027."
        self.assertFalse(validate_deadline_evidence(
            "2027-01-15",
            "The last date to submit the form is 15 January 2027. [Page 9]",
            source,
        ))

    def test_due_date_must_match_the_evidence_date(self):
        from utils.documents import validate_deadline_evidence

        source = "[Page 1]\\nThe last date to submit the form is 15 January 2027."
        self.assertFalse(validate_deadline_evidence(
            "2027-01-16",
            "The last date to submit the form is 15 January 2027. [Page 1]",
            source,
        ))

    def test_iso_date_is_not_misread_as_a_partial_numeric_date(self):
        dates = extract_dates("The event runs from 18 January 2027 to 20 January 2027.")
        self.assertEqual([item["date"] for item in dates], ["2027-01-18", "2027-01-20"])

    def test_event_period_and_activity_dates_are_not_deadlines(self):
        notice = (
            "Main exhibition 18–20 January 2027. "
            "Last date for registration 5 January 2027. "
            "Project abstract submission deadline 8 January 2027. "
            "Equipment requirements by 10 January 2027. "
            "Shortlisted teams announcement 12 January 2027. "
            "Project setup and inspection 17 January 2027. "
            "Technology and Software Projects 18 January 2027. "
            "Prize distribution 20 January 2027."
        )
        dates = {item["date"]: item for item in extract_dates(notice)}
        self.assertEqual(dates["2027-01-05"]["classification"], "registration_deadline")
        self.assertEqual(dates["2027-01-08"]["classification"], "abstract_submission_deadline")
        self.assertEqual(dates["2027-01-10"]["classification"], "equipment_deadline")
        self.assertEqual(dates["2027-01-12"]["classification"], "announcement_date")
        self.assertEqual(dates["2027-01-17"]["classification"], "setup_date")
        self.assertEqual(dates["2027-01-18"]["classification"], "event_date")
        self.assertEqual(dates["2027-01-20"]["classification"], "prize_distribution")
        self.assertTrue(dates["2027-01-05"]["possibly_deadline"])
        self.assertTrue(dates["2027-01-08"]["possibly_deadline"])
        self.assertTrue(dates["2027-01-10"]["possibly_deadline"])
        self.assertFalse(dates["2027-01-18"]["possibly_deadline"])

    def test_invalid_calendar_date_is_ignored(self):
        self.assertEqual(extract_dates("The deadline is 32/13/2027."), [])

    def test_no_date_returns_empty_list(self):
        self.assertEqual(extract_dates("Please contact the office for more details."), [])

    def test_date_range_preserves_both_endpoints(self):
        dates = extract_dates("Document verification will run from 24–26 December 2026, 10:00 AM to 3:00 PM.")
        self.assertEqual([item["date"] for item in dates], ["2026-12-24", "2026-12-26"])
        self.assertTrue(all(item["range_start"] == "2026-12-24" for item in dates))
        self.assertTrue(all(item["range_end"] == "2026-12-26" for item in dates))
        self.assertTrue(all("Document verification" in item["evidence"] for item in dates))

    def test_wrapped_evidence_is_joined_into_a_complete_sentence(self):
        dates = extract_dates("The correction window closes on 28 December 2026,\n4:00 PM. Students must correct errors before then.")
        self.assertEqual(dates[0]["date"], "2026-12-28")
        self.assertIn("4:00 PM", dates[0]["evidence"])

    def test_isolated_duplicate_date_fragment_is_not_added_as_evidence(self):
        dates = extract_dates("The form opens on 15 December 2026.\n15 December 2026")
        self.assertEqual(len(dates), 1)
        self.assertEqual(dates[0]["evidence"], "The form opens on 15 December 2026.")


    def test_table_dates_get_activity_specific_classifications(self):
        notice = (
            "Important dates Activity Date / time "
            "Online form opens 15 December 2026 "
            "Last date to submit the form 22 December 2026, 5:00 PM "
            "Document verification 24–26 December 2026, 10:00 AM–3:00 PM "
            "Correction window closes 28 December 2026, 4:00 PM"
        )
        dates = {item["date"]: item for item in extract_dates(notice)}
        self.assertEqual(dates["2026-12-15"]["classification"], "opening_date")
        self.assertFalse(dates["2026-12-15"]["possibly_deadline"])
        self.assertEqual(dates["2026-12-22"]["classification"], "submission_deadline")
        self.assertTrue(dates["2026-12-22"]["possibly_deadline"])
        self.assertEqual(dates["2026-12-24"]["classification"], "verification_window")
        self.assertFalse(dates["2026-12-24"]["possibly_deadline"])
        self.assertEqual(dates["2026-12-28"]["classification"], "correction_deadline")
        self.assertTrue(dates["2026-12-28"]["possibly_deadline"])

    def test_table_evidence_is_concise_and_date_specific(self):
        notice = (
            "Important dates Activity Date / time "
            "Online form opens 15 December 2026 "
            "Last date to submit the form 22 December 2026, 5:00 PM "
            "Document verification 24–26 December 2026, 10:00 AM–3:00 PM "
            "Correction window closes 28 December 2026, 4:00 PM"
        )
        dates = {item["date"]: item for item in extract_dates(notice)}
        self.assertIn("Online form opens", dates["2026-12-15"]["evidence"])
        self.assertNotIn("Last date to submit", dates["2026-12-15"]["evidence"])
        self.assertIn("Last date to submit", dates["2026-12-22"]["evidence"])
        self.assertIn("Document verification", dates["2026-12-24"]["evidence"])
        self.assertIn("Correction window closes", dates["2026-12-28"]["evidence"])
        self.assertLessEqual(len(dates["2026-12-28"]["evidence"]), 190)

    def test_header_date_evidence_keeps_date_label_without_truncated_prefix(self):
        dates = extract_dates(
            "Riverdale Institute of Technology Academic Affairs Office Kolkata "
            "NOTICE NO. RIT/AA/2026/047 DATE: 12 December 2026 "
            "ISSUED BY: Office of the Registrar APPLICABLE TO: All first-year students"
        )
        item = next(item for item in dates if item["date"] == "2026-12-12")
        self.assertEqual(item["evidence"], "DATE: 12 December 2026")
        self.assertNotIn("ISSUED BY", item["evidence"])
        self.assertFalse(item["evidence"].startswith("mic"))

    def test_opening_date_evidence_stops_before_following_student_instruction(self):
        dates = extract_dates(
            "Online form opens 15 December 2026 Students must complete the form "
            "and submit the required documents within the stated period."
        )
        item = next(item for item in dates if item["date"] == "2026-12-15")
        self.assertIn("Online form opens 15 December 2026", item["evidence"])
        self.assertNotIn("Students must", item["evidence"])

    def test_correction_evidence_stops_before_next_numbered_section(self):
        dates = extract_dates(
            "Correction window closes 28 December 2026, 4:00 PM "
            "2. Documents required A. Student identity card."
        )
        item = next(item for item in dates if item["date"] == "2026-12-28")
        self.assertIn("4:00 PM", item["evidence"])
        self.assertNotIn("Documents required", item["evidence"])

    def test_correction_deadline_remains_valid_deadline_evidence(self):
        from utils.documents import validate_deadline_evidence

        source = "[Page 1]\\nThe correction window closes on 28 December 2026 at 4:00 PM."
        self.assertTrue(validate_deadline_evidence(
            "2026-12-28",
            "The correction window closes on 28 December 2026 at 4:00 PM. [Page 1]",
            source,
        ))


    def test_header_date_is_not_clipped_after_long_institute_address(self):
        prefix = (
            "Riverdale Institute of Technology Academic Affairs Office, "
            "Administrative Block, Main Campus, Kolkata, West Bengal, India "
            "NOTICE NO. RIT/AA/2026/047 "
        )
        dates = extract_dates(prefix + "DATE: 12 December 2026 ISSUED BY: Registrar")
        item = next(item for item in dates if item["date"] == "2026-12-12")
        self.assertEqual(item["evidence"], "DATE: 12 December 2026")
        self.assertNotIn("Administrative", item["evidence"])
        self.assertNotIn("ISSUED BY", item["evidence"])

    def test_long_opening_label_is_kept_without_following_instruction(self):
        dates = extract_dates(
            "The online examination form for the First-Semester End-Term Examination "
            "will be available from 15 December 2026. Students must complete the form "
            "and upload the required documents within the stated period."
        )
        item = next(item for item in dates if item["date"] == "2026-12-15")
        self.assertIn("online examination form", item["evidence"])
        self.assertIn("available from 15 December 2026", item["evidence"])
        self.assertNotIn("Students must", item["evidence"])


    def test_expo_deadlines_are_classified_from_full_activity_phrases(self):
        notice = (
            "Registration opens 16 December 2026, 10:00 AM. "
            "Last date for registration 5 January 2027, 11:59 PM. "
            "Project abstracts must be uploaded separately under the Innovation Expo 2027 section by 8 January 2027, 5:00 PM. "
            "Teams requiring electrical connections or special equipment must submit their requirements by 10 January 2027. "
            "Shortlisted teams announcement 12 January 2027."
        )
        dates = {item["date"]: item for item in extract_dates(notice)}
        self.assertEqual(dates["2027-01-05"]["classification"], "registration_deadline")
        self.assertEqual(dates["2027-01-08"]["classification"], "abstract_submission_deadline")
        self.assertEqual(dates["2027-01-10"]["classification"], "equipment_deadline")
        self.assertIn("Project abstracts must be uploaded", dates["2027-01-08"]["evidence"])
        self.assertNotIn("Teams requiring", dates["2027-01-08"]["evidence"])
        self.assertIn("special equipment", dates["2027-01-10"]["evidence"])
        self.assertNotIn("Shortlisted teams announcement", dates["2027-01-10"]["evidence"])


if __name__ == "__main__":
    unittest.main()
