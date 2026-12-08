"""Quick check that the Groq API key and model in .env work."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from src.llm import Usage, chat, get_client  # noqa: E402

_, model = get_client()
response = chat([{"role": "user", "content": "Reply with exactly: Groq connection successful!"}], Usage(), temperature=0)
print("Model:", model)
print("Response:", response.choices[0].message.content)
