import unittest
from unittest.mock import patch
from types import SimpleNamespace

from src import agent


class TestAcademicAgent(unittest.TestCase):

    def test_department_question(self):

        answer = agent.ask_agent("정보융합공학과")

        self.assertIn("컴퓨터공학전공", answer)
        self.assertIn("AI전공", answer)
        self.assertIn("의생명융합전공", answer)

    def test_unrelated_question(self):

        answer = agent.ask_agent("오늘 날씨 어때?")

        self.assertIn("대학원 학사 정보", answer)

    @patch("src.agent.base_messages", [
        {"role": "system", "content": "Test instructions"}
    ])
    @patch("src.agent.client.chat.completions.create")
    def test_major_question(self, mock_groq):

        # Simulate a response from Groq
        mock_response = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="AI전공 학사 정보 테스트 답변입니다."
                    )
                )
            ]
        )

        mock_groq.return_value = mock_response

        # Call the actual agent function
        answer = agent.ask_agent("AI전공")

        # Check the response
        self.assertEqual(
            answer,
            "AI전공 학사 정보 테스트 답변입니다."
        )

        # Confirm that Groq was called
        mock_groq.assert_called_once()


if __name__ == "__main__":
    unittest.main()
    