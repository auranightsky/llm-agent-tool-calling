import unittest

from src.intent import classify_input


class TestIntent(unittest.TestCase):

    def test_department_input(self):
        result = classify_input("정보융합공학과")
        self.assertEqual(result["type"], "department")
        self.assertEqual(result["majors"], ["컴퓨터공학전공", "AI전공", "의생명융합전공"])

    def test_department_question(self):
        self.assertEqual(classify_input("정보융합공학과 전공 알려줘")["type"], "department")

    def test_major_only(self):
        self.assertEqual(classify_input("AI전공"), {"type": "major", "name": "AI전공"})
        self.assertEqual(classify_input("ai")["type"], "major")

    def test_major_with_punctuation(self):
        self.assertEqual(classify_input("AI?"), {"type": "major", "name": "AI전공"})
        self.assertEqual(classify_input("AI 전공"), {"type": "major", "name": "AI전공"})
        self.assertEqual(classify_input("컴퓨터공학!")["type"], "major")

    def test_summary_phrasings(self):
        for text in ["인공지능", "인공지능 전공 알려주세요", "AI 전공에 대해 알려줘", "AI전공 정리해줘",
                     "인공지능 전공 소개해 주세요", "AI 전공은?", "인공지능학과", "에이아이 전공",
                     "AI major", "Tell me about the AI major", "AI 전공 요약 좀"]:
            self.assertEqual(classify_input(text), {"type": "major", "name": "AI전공"}, text)
        self.assertEqual(classify_input("컴공")["name"], "컴퓨터공학전공")
        self.assertEqual(classify_input("바이오메디컬")["name"], "의생명융합전공")

    def test_specific_questions_are_not_summaries(self):
        for text in ["AI전공 이수학점", "인공지능 전공 학점 알려줘", "AI전공 수강신청", "AI 전공 교수님 정보",
                     "AI major courses", "AI7500846 알려줘", "AI 전공 뭐 들어야 해?"]:
            self.assertEqual(classify_input(text)["type"], "academic", text)

    def test_full_academic_question(self):
        result = classify_input("AI전공 졸업요건이 뭐야?")
        self.assertEqual(result["type"], "academic")
        self.assertEqual(result["major"], "AI전공")

    def test_question_without_major(self):
        self.assertEqual(classify_input("이번 학기 최대 몇 학점까지 신청할 수 있어?")["type"], "academic")

    def test_course_code(self):
        self.assertEqual(classify_input("AI7500822 is how many credits?")["type"], "academic")

    def test_latin_alias_whole_word(self):
        # "ai" inside "email" must not count as the AI major
        self.assertEqual(classify_input("send me an email")["type"], "out_of_scope")

    def test_out_of_scope(self):
        self.assertEqual(classify_input("오늘 날씨 어때?")["type"], "out_of_scope")
        self.assertEqual(classify_input("   ")["type"], "out_of_scope")


if __name__ == "__main__":
    unittest.main()
