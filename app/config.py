import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
PRIVATE = Path("private")
PRIVATE.mkdir(exist_ok=True, mode=0o700)
URL = os.getenv("DATABASE_URL", "sqlite:///private/nexora.db")
PROD = os.getenv("PRODUCTION") == "1"
ORIGIN = os.getenv("PUBLIC_ORIGIN", "http://127.0.0.1:8000").rstrip("/")
if PROD and not ORIGIN.startswith("https://"):
    raise RuntimeError("Configure PUBLIC_ORIGIN with HTTPS")
