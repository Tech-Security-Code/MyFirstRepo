import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
PRIVATE = Path(os.getenv("NEXORA_DATA", "private"))
PRIVATE.mkdir(parents=True, exist_ok=True, mode=0o700)
URL = os.getenv("DATABASE_URL", "sqlite:///" + (PRIVATE/"nexora.db").as_posix())
PROD = os.getenv("PRODUCTION") == "1"
ORIGIN = (os.getenv("PUBLIC_ORIGIN") or os.getenv("RENDER_EXTERNAL_URL")
          or "http://127.0.0.1:8000").rstrip("/")
if URL.startswith(("postgres://", "postgresql://")):
    URL = "postgresql+psycopg://" + URL.split("://", 1)[1]
if PROD and URL.startswith("sqlite") and os.getenv("RENDER"):
    raise RuntimeError("Set a persistent PostgreSQL DATABASE_URL on Render")
if PROD and not ORIGIN.startswith("https://"):
    raise RuntimeError("Configure PUBLIC_ORIGIN with HTTPS")
