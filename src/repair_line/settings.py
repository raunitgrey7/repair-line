"""Settings, read once from the environment or the .env file."""

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

POSTGRES_URL = os.getenv("POSTGRES_URL", "postgresql://repair:repair@127.0.0.1:5544/repair")
MONGO_URL = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27044")
MONGO_DB = os.getenv("MONGO_DB", "repair")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
CHAT_MODEL = os.getenv("CHAT_MODEL", "qwen3.5:9b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")

SLOTS = ("09-11", "11-13", "14-16", "16-18")
MAX_CALL_ATTEMPTS = 2  # an unanswered call is tried once more
MAX_WRONG_KEYS = 2  # after the second wrong key a human takes over
MAX_DETAIL_TURNS = 4  # questions the detail agent may ask in one call
