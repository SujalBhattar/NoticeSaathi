import json
import unittest
from unittest.mock import MagicMock, patch

from utils.ai import AIError, ask_notice_ai


class NoticeAITests(unittest.TestCase):
    def _mock_response(self, body):
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = json.dumps(body).encode("utf-8")
        return response

    @patch("utils.ai.urllib.request.urlopen")
    def test_first_turn_without_history_sends_retrieved_document(self, urlopen):
        urlopen.return_value = self._mock_response({"message": {"content": "Submit by 15 January [Page 2]."}})
        answer = ask_notice_ai("[Page 1]\nGeneral info\n[Page 2]\nSubmit by 15 January 2027.", "Explain the deadline")
        self.assertIn("15 January", answer)
        payload = json.loads(urlopen.call_args.args[0].data.decode("utf-8"))
        self.assertIn("[Page 2]", payload["messages"][-1]["content"])
        self.assertEqual(payload["messages"][0]["role"], "system")

    @patch("utils.ai.urllib.request.urlopen")
    def test_system_prompt_requires_page_evidence_for_key_facts(self, urlopen):
        urlopen.return_value = self._mock_response({"message": {"content": "Deadline [Page 2]."}})
        ask_notice_ai(
            "[Page 2]\\nLast date is 15 January 2027.",
            "What is the deadline?",
            language="Hindi",
        )
        payload = json.loads(urlopen.call_args.args[0].data.decode("utf-8"))
        prompt = payload["messages"][0]["content"]
        self.assertIn("Always cite dates, deadlines, eligibility, fees", prompt)
        self.assertIn("Respond in Hindi", prompt)

    @patch("utils.ai.urllib.request.urlopen")
    def test_chat_history_is_included_in_order(self, urlopen):
        urlopen.return_value = self._mock_response({"message": {"content": "It is 15 January [Page 2]."}})
        history = [
            {"role": "user", "content": "What is the deadline?"},
            {"role": "assistant", "content": "I will check the notice."},
        ]
        ask_notice_ai("[Page 2]\nDeadline: 15 January 2027.", "Answer the follow-up", history=history)
        payload = json.loads(urlopen.call_args.args[0].data.decode("utf-8"))
        self.assertEqual([m["role"] for m in payload["messages"]], ["system", "user", "assistant", "user"])

    @patch("utils.ai.urllib.request.urlopen")
    def test_empty_model_response_is_reported(self, urlopen):
        urlopen.return_value = self._mock_response({"message": {"content": ""}})
        with self.assertRaises(AIError):
            ask_notice_ai("[Page 1]\nNotice text", "Explain this notice")

    def test_empty_notice_is_rejected_before_network_call(self):
        with self.assertRaises(ValueError):
            ask_notice_ai("  ", "Explain this notice")


if __name__ == "__main__":
    unittest.main()
