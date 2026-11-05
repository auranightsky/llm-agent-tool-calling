import unittest

from src.intent import classify_input


class TestIntentClassification(unittest.TestCase):

    def test_department_input(self):
        result = classify_input("정보융합공학과")

        self.assertEqual(result["type"], "department")
        self.assertEqual(
            result["majors"],
            ["컴퓨터공학전공", "AI전공", "의생명융합전공"]
        )

    def test_ai_major_input(self):
        result = classify_input("AI전공")

        self.assertEqual(result["type"], "major")
        self.assertEqual(result["name"], "AI전공")

    def test_ai_alias_input(self):
        result = classify_input("ai")

        self.assertEqual(result["type"], "major")
        self.assertEqual(result["name"], "AI전공")

    def test_out_of_scope_input(self):
        result = classify_input("오늘 날씨 어때?")

        self.assertEqual(result["type"], "out_of_scope")

    def test_empty_input(self):
        result = classify_input("   ")

        self.assertEqual(result["type"], "out_of_scope")


if __name__ == "__main__":
    unittest.main()