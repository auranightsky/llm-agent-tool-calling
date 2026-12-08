"""Central configuration: environment variables, official sources, student profile."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=True)  # values in .env win over variables already set in the shell

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = PROJECT_ROOT / "logs"
LOCAL_DATA_DIR = PROJECT_ROOT / "data"
OFFERINGS_DIR = LOCAL_DATA_DIR / "offerings"   # 개설강좌일람표 exported from the student system
TARGET_SEMESTER = "2026학년도 2학기"


def get_groq_settings():
    """Read the Groq API key and model name. Raises a clear error if missing."""
    api_key = os.getenv("GROQ_API_KEY")
    model_name = os.getenv("MODEL_NAME")
    if not api_key:
        raise ValueError("GROQ_API_KEY is missing. Copy .env.example to .env and fill it in.")
    if not model_name:
        raise ValueError("MODEL_NAME is missing. Copy .env.example to .env and fill it in.")
    return api_key, model_name


# Official PNU sources used by the assistant.
# `local_file` is an optional copy in ./data for offline, reproducible runs.
OFFICIAL_SOURCES = [
    {
        "id": "curriculum",
        "title": "정보융합공학과 대학원 교육과정",
        "url": "https://bme.pusan.ac.kr/bbs/bme/2309/1505885/download.do",
        "local_file": "curriculum.pdf",
        "role": "교육과정(curriculum) 자료: 전공별 교과목 코드, 과목명, 학점. 개설 여부의 증거가 아님.",
    },
    {
        "id": "semester_guidance",
        "title": "2026학년도 2학기 학사 안내",
        "url": "https://cse.pusan.ac.kr/bbs/cse/2058/1520167/download.do",
        "local_file": "semester_guidance.pdf",
        "role": "학기 학사 안내 자료: 수강신청, 학점 제한, 논문연구 등 해당 학기 규정.",
    },
]


STUDENT_PROFILE = {
    "university": "부산대학교",
    "department": "정보융합공학과",
    "major": "AI전공",
    "degree": "석사과정",
    "admission_semester": "2026년 9월 (2학기)",
    "target_semester": "2026학년도 2학기",
}


def profile_text():
    p = STUDENT_PROFILE
    return (
        "학생 학업 프로필 (이미 확인된 정보, 다시 묻지 말 것):\n"
        f"- 대학교: {p['university']}\n"
        f"- 학과: {p['department']}\n"
        f"- 전공: {p['major']}\n"
        f"- 학위: {p['degree']}\n"
        f"- 입학 학기: {p['admission_semester']}\n"
        f"- 대상 학기: {p['target_semester']}\n"
    )
