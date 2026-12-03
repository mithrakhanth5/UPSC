import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

BASE_DIR = Path(__file__).resolve().parent.parent

# Gemini API Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_FALLBACK_MODELS = [
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.1-flash-lite",
]

# Google Drive Configuration for UPSC Books
GOOGLE_DRIVE_FOLDER_URL = os.getenv(
    "GOOGLE_DRIVE_FOLDER_URL",
    "https://drive.google.com/drive/folders/1dVp6n_6Zgu3cY9ZPQRBcujRYp46aQIhp?usp=sharing"
)
GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON = os.getenv("GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON", "")

# Email SMTP Configuration (Gmail)
GMAIL_USER = os.getenv("GMAIL_USER", "smithrakhanth4@gmail.com")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD", "")
RECIPIENT_EMAIL = os.getenv("RECIPIENT_EMAIL", "s.mithrakhanth@gmail.com")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))

# Telegram Mentor Bot Configuration
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# Aspirant & Target Profile
ASPIRANT_NAME = os.getenv("ASPIRANT_NAME", "Mithrakhanth - UPSC Aspirant")
TARGET_EXAM = os.getenv("TARGET_EXAM", "UPSC Civil Services (300-Day Mastery Plan)")
TARGET_YEAR = os.getenv("TARGET_YEAR", "2026-2027")
TOTAL_PLAN_DAYS = 300
TARGET_TIMEZONE = "Asia/Kolkata (IST - Tamil Nadu, UTC+05:30)"
DAILY_TRIGGER_TIME_IST = "05:00 AM IST"

# File Paths
DATA_DIR = BASE_DIR / "data"
CONFIG_DIR = BASE_DIR / "config"
SYLLABUS_DIR = DATA_DIR / "syllabus"
STATE_FILE_PATH = DATA_DIR / "state.json"
HISTORY_FILE_PATH = DATA_DIR / "history.json"
CHAT_HISTORY_FILE_PATH = DATA_DIR / "chat_history.json"
TELEGRAM_STATE_FILE_PATH = DATA_DIR / "telegram_state.json"
SYLLABUS_FILE_PATH = CONFIG_DIR / "syllabus_upsc_300.json"
OFFICIAL_SYLLABUS_PATH = SYLLABUS_DIR / "OFFICIAL_UPSC_IFS_SYLLABUS.md"
