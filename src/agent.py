import os

from dotenv import load_dotenv
from groq import Groq

from src.prompts import SYSTEM_PROMPT
from src.tools import extract_pdf_text

# 1. Load environment variables
load_dotenv()


# 2. Get API key and model name
api_key = os.getenv("GROQ_API_KEY")
model_name = os.getenv("MODEL_NAME")

if not api_key:
    raise ValueError("GROQ_API_KEY is missing!")

if not model_name:
    raise ValueError("MODEL_NAME is missing!")


# 3. Connect to Groq
client = Groq(api_key=api_key)


# 4. Initialize conversation history
# 5. Load the 2026 Fall semester guidance
# 1. Load the AI curriculum
CURRICULUM_PDF_URL = "https://bme.pusan.ac.kr/bbs/bme/2309/1505885/download.do"

curriculum_text = extract_pdf_text(CURRICULUM_PDF_URL)


# 2. Remove the Biomedical Convergence section
biomedical_start = curriculum_text.find("IC6001040")

if biomedical_start != -1:
    curriculum_text = curriculum_text[:biomedical_start]


# 3. Load the 2026 Fall semester guidance
SEMESTER_GUIDANCE_PDF_URL = "https://cse.pusan.ac.kr/bbs/cse/2058/1520167/download.do"

semester_guidance_text = extract_pdf_text(SEMESTER_GUIDANCE_PDF_URL)

# 5. Initialize conversation history
messages = [
    {
        "role": "system",
        "content": SYSTEM_PROMPT
    },

    # Initial student profile
    {
        "role": "system",
        "content": """
        INITIAL STUDENT PROFILE:

        University: Pusan National University
        Department: 정보융합공학과
        Major: AI전공
        Degree: Master's
        Admission semester: September 2026 (2학기)
        Target semester: 2026 Fall (2학기)

        IMPORTANT:
        These details are already confirmed.
        Do not ask the student to provide them again.
        Use this profile unless the student corrects it.
        """
    },

    # Official PDF information
    {
        "role": "system",
        "content": f"""
        OFFICIAL SOURCE 1: PNU AI MAJOR CURRICULUM

        {curriculum_text}

        OFFICIAL SOURCE 2: PNU 2026 FALL SEMESTER GUIDANCE

        {semester_guidance_text}

        INSTRUCTIONS:

        1. Use Source 1 for AI-major curriculum information.
        2. Use Source 2 for semester registration and academic rules.
        3. Never confuse curriculum courses with actual semester offerings.
        4. Never invent missing academic information.
        5. If the sources do not contain an answer, say so clearly.
        """
    }
]

# 5. Create the agent function
def ask_agent(user_question):

    # Add student's question to conversation
    messages.append({
        "role": "user",
        "content": user_question
    })

    # Send conversation to Groq
    response = client.chat.completions.create(
        model=model_name,
        messages=messages,
        temperature=0,
        max_completion_tokens=3500
    )

    answer = response.choices[0].message.content

    print("\nDEBUG finish reason:", response.choices[0].finish_reason)
    print("DEBUG content:", repr(answer))
    print("DEBUG reasoning:", repr(response.choices[0].message.reasoning))
    print("DEBUG usage:", response.usage)

    if not answer:
        answer = "The model returned an empty response."
    messages.append({"role": "assistant", "content": answer})

    return answer


# 6. Run the agent
if __name__ == "__main__":

    print("\n========================================")
    print("   PNU GRADUATE ACADEMIC ASSISTANT")
    print("========================================")
    print("Ask me about graduate academic requirements.")
    print("Type 'exit' to stop.\n")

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