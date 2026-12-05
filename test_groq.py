
import os
from dotenv import load_dotenv

load_dotenv(override=True)

key = os.getenv("GROQ_API_KEY", "").strip()

print("API key found:", bool(key))
print("Starts with gsk_:", key.startswith("gsk_"))
print("Key length:", len(key))
print("Model:", os.getenv("GROQ_MODEL"))
