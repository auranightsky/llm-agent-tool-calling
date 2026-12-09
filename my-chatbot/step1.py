# This code calls an LLM. 
# You send one question to the model through Groq, 
# and the model answers from what it learned in training.

import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv(override=True)

client = Groq(api_key=os.getenv("GROQ_API_KEY"))
response = client.chat.completions.create(
    model=os.getenv("MODEL_NAME"),
    messages=[{
        "role": "user",
        # change the content here 
        "content":"부산대학교 AI전공 석사과정 수료학점은?"
    }],
    temperature=0 
)

# the answer text
print(response.choices[0].message.content)
# how many token this cost
print("Token usage",response.usage.total_tokens)