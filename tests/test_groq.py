import os
from dotenv import load_dotenv
from groq import Groq


# 1. Load environment variables from .env
load_dotenv()


# 2. Read API key and model name
api_key = os.getenv("GROQ_API_KEY")
model_name = os.getenv("MODEL_NAME")


# 3. Check environment variables
if not api_key:
    raise ValueError("GROQ_API_KEY is missing from .env")

if not model_name:
    raise ValueError("MODEL_NAME is missing from .env")


# 4. Create Groq client
client = Groq(api_key=api_key)


# 5. Send a test request to Groq
print("Connecting to Groq...")

response = client.chat.completions.create(
    model=model_name,
    messages=[
        {
            "role": "system",
            "content": "You are a helpful AI assistant."
        },
        {
            "role": "user",
            "content": "Reply with exactly: Groq connection successful!"
        }
    ],
    temperature=0
)


# 6. Display the response
answer = response.choices[0].message.content

print("\n========== GROQ TEST ==========")
print("Model:", model_name)
print("Response:", answer)
print("Status: Connection successful!")
print("===============================")