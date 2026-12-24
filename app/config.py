"""Static configuration for the Cyber Patrolling Workbench backend.

Everything here is local: a SQLite file, no cloud service, no external API.
The local language model is optional and is never required to serve a request.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DEMO_DIR = DATA_DIR / "demo"
SCHEMA_PATH = Path(__file__).resolve().with_name("schema.sql")
DB_PATH = Path(os.environ.get("CPW_DB", str(DATA_DIR / "workbench.db")))

VERSION = "0.1.0"
SERVICE_NAME = "cyber-patrolling-workbench-backend"

BANNER = ("Decision-support only. AI outputs are recommendations and need "
          "human verification.")

# DEMO_MODE is on by default. It only changes what the UI is told: the data is
# synthetic either way and nothing leaves the machine.
DEMO_MODE = os.environ.get("DEMO_MODE", "1").strip().lower() not in ("0", "false", "no", "off")

LLM_ENDPOINT = os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")
LLM_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.1:8b")

TOKEN_TTL_HOURS = int(os.environ.get("CPW_TOKEN_TTL_HOURS", "12"))

CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

IST = "Asia/Kolkata"
