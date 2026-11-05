import os

from dotenv import load_dotenv
from groq import Groq, APIStatusError, APIConnectionError

from src.intent import classify_input
from src.course_data import courses
from src.prompts import SYSTEM_PROMPT
from src.tools import extract_pdf_text


# ==========================================
# 1. Load environment variables
# ==========================================

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
model_name = os.getenv("MODEL_NAME")

if not api_key:
    raise ValueError("GROQ_API_KEY is missing!")

if not model_name:
    raise ValueError("MODEL_NAME is missing!")


# ==========================================
# 2. Connect to Groq
# ==========================================

client = Groq(api_key=api_key)


# ==========================================
# 3. Initialize base messages
# ==========================================

base_messages = []


def initialize_agent():

    global base_messages

    print("Initializing academic assistant...")

    # Download AI curriculum
    CURRICULUM_PDF_URL = (
        "https://bme.pusan.ac.kr/bbs/bme/2309/1505885/download.do"
    )

    curriculum_text = extract_pdf_text(CURRICULUM_PDF_URL)

    # Remove Biomedical Convergence section
    biomedical_start = curriculum_text.find("IC6001040")

    if biomedical_start != -1:
        curriculum_text = curriculum_text[:biomedical_start]

    # Download 2026 Fall semester guidance
    SEMESTER_GUIDANCE_PDF_URL = (
        "https://cse.pusan.ac.kr/bbs/cse/2058/1520167/download.do"
    )

    semester_guidance_text = extract_pdf_text(
        SEMESTER_GUIDANCE_PDF_URL
    )

    # Create base messages
    base_messages = [

        # System instructions
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        },

        # Student profile
        {
            "role": "system",
            "content": """
학생 학업 프로필:

대학교: 부산대학교
학과: 정보융합공학과
전공: AI전공
학위: 석사과정
입학 학기: 2026년 9월 (2학기)
대상 학기: 2026학년도 2학기

중요 사항:
위 정보는 이미 확인된 정보입니다.
학생에게 다시 질문하지 마세요.
학생이 정보를 수정하지 않는 한 이 프로필을 사용하세요.
"""
        },

        # Official academic information
        {
            "role": "system",
            "content": f"""
공식 자료 1: 부산대학교 AI전공 교육과정

확인된 교과목 데이터:
{courses}

교육과정 PDF 내용:
{curriculum_text}


공식 자료 2: 2026학년도 2학기 학사 안내

{semester_guidance_text}


정보 활용 지침:

1. 자료 1은 AI전공 교육과정 확인에 사용하세요.
2. 자료 2는 수강신청 및 학사 규정 확인에 사용하세요.
3. 교육과정에 있는 과목과 실제 개설 과목을 혼동하지 마세요.
4. 확인되지 않은 학사 정보를 만들어내지 마세요.
5. 자료에서 정보를 찾을 수 없다면 확인할 수 없다고 설명하세요.
6. 교과목 코드, 과목명, 학점 및 졸업 요건을 추측하지 마세요.
7. 필수 과목 여부는 공식 자료에서 확인된 경우에만 표시하세요.
8. 답변에 실제 공식 자료의 URL을 포함하세요.
9. 확인된 정보와 확인되지 않은 정보를 구분하세요.
"""
        }
    ]

    print("Academic assistant initialized successfully!")


# ==========================================
# 4. Create the agent function
# ==========================================

def ask_agent(user_question):

    # Classify the user's input
    intent = classify_input(user_question)

    # Handle unrelated questions
    if intent["type"] == "out_of_scope":
        return (
            "이 질문은 제 답변 범위에 포함되지 않습니다. "
            "저는 대학원 학사 정보만 제공합니다."
        )

    # Handle department queries
    if intent["type"] == "department":

        return (
            f"학과: {intent['name']}\n"
            f"대학원 전공:\n"
            + "\n".join(
                f"- {major}" for major in intent["majors"]
            )
        )

    # Handle major queries
    if intent["type"] == "major":

        user_question = (
            f"{intent['name']} 대학원 전공에 관한 "
            "종합적인 학사 정보를 정리해 주세요."
        )

    # Check whether the agent has been initialized
    if not base_messages:
        return "학사 정보가 아직 초기화되지 않았습니다."

    # Create a fresh message list for this request
    request_messages = base_messages + [
        {
            "role": "user",
            "content": user_question
        }
    ]

    # Send the request to Groq
    try:

        response = client.chat.completions.create(
            model=model_name,
            messages=request_messages,
            temperature=0,
            max_completion_tokens=3500
        )

        answer = response.choices[0].message.content

        if not answer:
            return "답변을 생성하지 못했습니다. 다시 질문해 주세요."

        return answer

    except APIStatusError as error:

        if error.status_code == 429:
            return "현재 요청이 많습니다. 잠시 후 다시 시도해 주세요."

        if error.status_code == 413:
            return "질문에 포함된 정보가 너무 많습니다."

        return "AI 서비스에서 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."

    except APIConnectionError:

        return "AI 서비스에 연결할 수 없습니다. 인터넷 연결을 확인해 주세요."


# ==========================================
# 5. Run the agent
# ==========================================

if __name__ == "__main__":

    initialize_agent()

    print("\n========================================")
    print("   PNU GRADUATE ACADEMIC ASSISTANT")
    print("========================================")
    print("대학원 학사 정보에 관해 질문하세요.")
    print("종료하려면 'exit'를 입력하세요.\n")

    while True:

        user_question = input("You: ")

        if user_question.lower() == "exit":
            print("Goodbye!")
            break

        if not user_question.strip():
            continue

        answer = ask_agent(user_question)

        print("\nAssistant:", answer)
        print("\n----------------------------------------")