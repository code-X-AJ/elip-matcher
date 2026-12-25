import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://app:app@localhost:5433/matcher",
)

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq")  # "gemini" or "groq"

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_RPM = int(os.getenv("GROQ_RPM", "2"))  # token cap (8K/min) is the real limit

MAX_THROTTLE_WAIT = float(os.getenv("MAX_THROTTLE_WAIT", "15"))

GROQ_REASONING_EFFORT = os.getenv("GROQ_REASONING_EFFORT", "")  # "", low, medium, high
RETRY_MAX_WAIT = float(os.getenv("RETRY_MAX_WAIT", "75"))

# MATCH_PIPELINE = os.getenv("MATCH_PIPELINE", "snippet")  # snippet | cards
MATCH_PIPELINE = os.getenv("MATCH_PIPELINE", "cards")  # snippet | cards
CARDED_ONLY = os.getenv("CARDED_ONLY", "1") == "1"  # search only jobs that have a card