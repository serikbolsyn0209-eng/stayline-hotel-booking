import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
APP_DIR = BASE_DIR / "app"
UPLOAD_DIR = APP_DIR / "static" / "uploads"
EMAIL_LOG_FILE = BASE_DIR / "email_notifications.log"

SECRET_KEY = os.getenv("SECRET_KEY", "stayline-super-secret-jwt-key-change-in-production-2026")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'stayline.db').as_posix()}")

# Optional SMTP settings (falls back to local email log if SMTP_HOST is empty)
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "noreply@stayline.local")

MAX_UPLOAD_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

EXTRA_SERVICES = {
    "breakfast": {"price_per_night": 6500.0, "per_night": True},
    "transfer": {"price_per_night": 12000.0, "per_night": False},
    "late_checkout": {"price_per_night": 8500.0, "per_night": False},
}
