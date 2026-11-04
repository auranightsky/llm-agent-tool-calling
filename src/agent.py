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
# 4. Load the official PNU curriculum
CURRICULUM_PDF_URL = "https://bme.pusan.ac.kr/bbs/bme/2309/1505885/download.do"

curriculum_text = extract_pdf_text(CURRICULUM_PDF_URL)

# Keep only the AI major curriculum
biomedical_start = curriculum_text.find("IC6001040")

if biomedical_start != -1:
    curriculum_text = curriculum_text[:biomedical_start]

# 5. Initialize conversation history
messages = [
    {
        "role": "system",
        "content": SYSTEM_PROMPT
    },
    {
        "role": "system",
        "content": f"""
OFFICIAL PNU AI MAJOR CURRICULUM:

{curriculum_text}

Use this document when answering questions about
the AI major curriculum.

Do not assume that every listed course is offered
in the current semester.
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
        temperature=0
    )

    # Extract AI response
    answer = response.choices[0].message.content

    # Save AI response to conversation
    messages.append({
        "role": "assistant",
        "content": answer
    })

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