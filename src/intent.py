"""Rule-based intent routing.

Recognizes department and major names (Korean and English), course codes and academic
keywords anywhere in the input. Department and out-of-scope inputs are answered without
the LLM. An input that names a major and otherwise contains only filler words
("AI?", "인공지능 전공 알려줘", "Tell me about the AI major") gets the major summary;
every other academic question goes to the agent.
"""

import re

DEPARTMENT = {
    "정보융합공학과": ["컴퓨터공학전공", "AI전공", "의생명융합전공"]
}

MAJOR_ALIASES = {
    "ai전공": "AI전공",
    "ai": "AI전공",
    "artificial intelligence": "AI전공",
    "인공지능전공": "AI전공",
    "인공지능": "AI전공",
    "컴퓨터공학전공": "컴퓨터공학전공",
    "컴퓨터공학": "컴퓨터공학전공",
    "computer engineering": "컴퓨터공학전공",
    "의생명융합전공": "의생명융합전공",
    "의생명융합": "의생명융합전공",
    "biomedical convergence": "의생명융합전공",
    "에이아이": "AI전공",
    "컴공": "컴퓨터공학전공",
    "의생명": "의생명융합전공",
    "바이오메디컬": "의생명융합전공",
    "biomedical": "의생명융합전공",
}

# Words that do not change what is asked: "AI전공 알려줘" means the same as "AI전공".
SUMMARY_FILLERS = [
    "알려주시겠어요", "알려주세요", "알려줄래", "알려주라", "알려줘", "알려", "소개해주세요", "소개해줘", "소개해", "소개",
    "정리해주세요", "정리해줘", "정리", "요약해주세요", "요약해줘", "요약", "설명해주세요", "설명해줘", "설명", "안내",
    "정보", "궁금합니다", "궁금해요", "궁금해", "에대해서", "에대해", "대해서", "대해", "관해서", "관해", "관련",
    "뭐예요", "뭐에요", "뭐야", "어때요", "어때", "부탁해요", "부탁", "주세요", "해주세요", "해줘", "전공", "학과",
    "summarize", "summary", "information", "overview", "please", "about", "major", "program", "info", "tell",
    "give", "what", "the", "me", "is", "좀", "은", "는", "이", "가", "을", "를", "의", "에", "요", "줘", "해",
]

ACADEMIC_KEYWORDS = [
    "학점", "졸업", "수강", "신청", "과목", "교과", "교육과정", "커리큘럼", "논문", "학기",
    "등록", "개설", "필수", "선수", "이수", "학위", "석사", "박사", "강의", "시험", "휴학",
    "재수강", "재이수", "전공", "대학원", "연구", "지도교수", "강좌", "수료", "성적", "취소",
    "정정", "유학생", "면제", "등록금", "교수", "기말", "중간고사", "credit", "course", "curriculum",
    "thesis", "graduat", "semester", "registration", "enrol", "enroll", "requirement",
]

COURSE_CODE_RE = re.compile(r"\b[a-z]{2}\d{7}\b")


def normalize_input(user_input):
    return " ".join(user_input.strip().casefold().split())


def _contains_alias(text, alias):
    # Latin aliases (e.g. "ai") must be whole words so "email" does not match.
    if re.fullmatch(r"[a-z ]+", alias):
        return re.search(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", text) is not None
    return alias in text


def _only_fillers_left(text):
    """True if nothing but major/department names and filler words remain."""
    for alias in sorted(MAJOR_ALIASES, key=len, reverse=True):
        if re.fullmatch(r"[a-z ]+", alias):
            text = re.sub(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", " ", text)
        else:
            text = text.replace(alias, " ")
    for department in DEPARTMENT:
        text = text.replace(normalize_input(department), " ")
    rest = re.sub(r"[\s?!.,~:;'\"()]+", "", text)
    changed = True
    while rest and changed:
        before = rest
        for filler in sorted(SUMMARY_FILLERS, key=len, reverse=True):
            rest = rest.replace(filler, "")
        changed = rest != before
    return rest == ""


def classify_input(user_input):
    """Classify the input.

    Returns one of:
      department  - input is only a department name (answered without the LLM)
      major       - input is only a major name (summary request)
      academic    - any academic question; `major` is set if one is mentioned
      out_of_scope
    """
    normalized = normalize_input(user_input)
    if not normalized:
        return {"type": "out_of_scope"}

    for department, majors in DEPARTMENT.items():
        if normalized == normalize_input(department):
            return {"type": "department", "name": department, "majors": majors}

    mentioned_major = None
    for alias in sorted(MAJOR_ALIASES, key=len, reverse=True):
        if _contains_alias(normalized, alias):
            mentioned_major = MAJOR_ALIASES[alias]
            break

    if mentioned_major and not COURSE_CODE_RE.search(normalized) and _only_fillers_left(normalized):
        return {"type": "major", "name": mentioned_major}

    mentions_department = any(normalize_input(d) in normalized for d in DEPARTMENT)
    has_keyword = any(k in normalized for k in ACADEMIC_KEYWORDS)
    has_code = COURSE_CODE_RE.search(normalized) is not None

    # "정보융합공학과 전공 알려줘" -> list majors without calling the LLM
    if mentions_department and not mentioned_major:
        other_keywords = [k for k in ACADEMIC_KEYWORDS if k in normalized and k not in ("전공", "대학원")]
        if not other_keywords:
            department = next(d for d in DEPARTMENT if normalize_input(d) in normalized)
            return {"type": "department", "name": department, "majors": DEPARTMENT[department]}

    if mentioned_major or mentions_department or has_keyword or has_code:
        return {"type": "academic", "major": mentioned_major}

    return {"type": "out_of_scope"}
