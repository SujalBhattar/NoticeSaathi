import unittest

from utils.retrieval import retrieve_relevant_pages, split_pages


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.document = "\n\n".join(
            f"[Page {number}]\n" + (
                "Scholarship application deadline is 15 January 2027. Submit income certificate."
                if number == 8 else
                f"General campus information and facilities section {number}."
            )
            for number in range(1, 13)
        )

    def test_split_preserves_page_numbers(self):
        pages = split_pages(self.document)
        self.assertEqual(len(pages), 12)
        self.assertEqual(pages[7][0], 8)

    def test_retrieval_selects_relevant_page_and_keeps_marker(self):
        selected = retrieve_relevant_pages(self.document, "What is the scholarship application deadline?", max_pages=3)
        self.assertIn("[Page 8]", selected)
        self.assertNotIn("[Page 1]", selected)
        self.assertLessEqual(selected.count("[Page "), 3)

    def test_generic_summary_samples_across_entire_notice(self):
        selected = retrieve_relevant_pages(self.document, "Explain this notice", max_pages=4)
        self.assertIn("[Page 1]", selected)
        self.assertIn("[Page 12]", selected)
        self.assertLessEqual(selected.count("[Page "), 4)

    def test_short_document_is_returned_unchanged(self):
        short = "[Page 1]\nHello"
        self.assertEqual(retrieve_relevant_pages(short, "hello"), short)


if __name__ == "__main__":
    unittest.main()
