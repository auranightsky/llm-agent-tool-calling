import os
import json

from dotenv import load_dotenv
from groq import Groq

from src.prompts import SYSTEM_PROMPT
from src.tools import search_courses_local


# =====================================
# 1. LOAD ENVIRONMENT VARIABLES
# =====================================

load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")
MODEL_NAME = os.getenv("MODEL_NAME")

if not API_KEY:
    raise ValueError("GROQ_API_KEY is missing from .env")

if not MODEL_NAME:
    raise ValueError("MODEL_NAME is missing from .env")


# =====================================
# 2. CONNECT TO GROQ
# =====================================

client = Groq(api_key=API_KEY)


# =====================================
# 3. DEFINE AVAILABLE TOOLS
# =====================================

TOOLS = [
    {
        "type": "function",

        "function": {
            "name": "search_courses_local",

            "description": (
                "Search the local PNU course catalogue "
                "by course name, department, or professor."
            ),

            "parameters": {
                "type": "object",

                "properties": {

                    "course_name": {
                        "type": "string",
                        "description": "Course name to search for."
                    },

                    "department": {
                        "type": "string",
                        "description": "Department name to search for."
                    },

                    "professor": {
                        "type": "string",
                        "description": "Professor name to search for."
                    }

                },

                "required": [],

                "additionalProperties": False
            }
        }
    }
]


# =====================================
# 4. CONNECT TO PYTHON FUNCTIONS
# =====================================

AVAILABLE_TOOLS = {"search_courses_local": search_courses_local}


# =====================================
# 5. IMPLEMENT THE LLM AGENT
# =====================================

def run_agent(user_question):

    # Store the conversation
    messages = [

        {
            "role": "system",
            "content": SYSTEM_PROMPT
        },

        {
            "role": "user",
            "content": user_question
        }

    ]

    # Prevent infinite tool-calling loops
    for _ in range(5):

        # Send the question and tool definitions to Groq
        response = client.chat.completions.create(

            model=MODEL_NAME,

            messages=messages,

            tools=TOOLS,

            tool_choice="auto",

            temperature=0

        )

        # Get the LLM response
        assistant_message = response.choices[0].message

        # Add the response to conversation history
        messages.append(
            assistant_message.model_dump(exclude_none=True)
        )

        # Check whether the LLM wants to call a tool
        if not assistant_message.tool_calls:

            # No tool call: return the final answer
            return assistant_message.content or ""

        # Execute the requested tools
        for tool_call in assistant_message.tool_calls:

            tool_name = tool_call.function.name

            # Convert JSON arguments into Python dictionary
            arguments = json.loads(
                tool_call.function.arguments
            )

            print(f"\n[Tool Selected]: {tool_name}")
            print(f"[Arguments]: {arguments}")

            # Check whether the tool is registered
            if tool_name not in AVAILABLE_TOOLS:

                tool_result = {
                    "error": f"Unknown tool: {tool_name}"
                }

            else:

                try:

                    # Execute the Python function
                    tool_result = AVAILABLE_TOOLS[tool_name](
                        **arguments
                    )

                except (ValueError, TypeError) as error:

                    tool_result = {
                        "error": str(error)
                    }

            print("[Tool Executed Successfully]")

            # Send the tool result back to the LLM
            messages.append({

                "role": "tool",

                "tool_call_id": tool_call.id,

                "content": json.dumps(
                    tool_result,
                    ensure_ascii=False,
                    default=str
                )

            })

    return "Maximum tool-calling limit reached."


# =====================================
# 6. RUN THE AGENT
# =====================================

if __name__ == "__main__":

    print("\n================================")
    print("   PNU COURSE SEARCH AGENT")
    print("   Powered by Groq")
    print("================================\n")

    print("Type 'exit' to stop.\n")

    while True:

        user_question = input("You: ").strip()

        if user_question.lower() in ["exit", "quit"]:

            print("Goodbye!")
            break

        if not user_question:
            continue

        try:

            answer = run_agent(user_question)

            print("\nAgent:", answer)

            print("\n--------------------------------\n")

        except Exception as error:

            print("\nError:", error)
            print()