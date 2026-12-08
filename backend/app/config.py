import os
from pathlib import Path

KNOWLEDGE_SERVICE_URL = os.getenv("KNOWLEDGE_SERVICE_URL", "http://127.0.0.1:8001")
ML_SERVICE_URL = os.getenv("ML_SERVICE_URL", "http://127.0.0.1:8002")
DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
HISTORY_DB = DATA_DIR / "history.db"

