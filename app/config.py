"""Application settings, read from environment variables (or a .env file)."""
import os

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/streamreel",
)

# IMPORTANT: override SECRET_KEY in production (e.g. `openssl rand -hex 32`).
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-key-change-me-in-production-0123456789")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

# A default admin account is created on first start if it does not exist.
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@streamreel.com")
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")

# Insert a starter catalogue (public sample videos) when the content table is empty.
SEED_SAMPLE_CONTENT = os.getenv("SEED_SAMPLE_CONTENT", "true").lower() == "true"

MAX_PROFILES_PER_USER = 5
KIDS_RATINGS = ("G", "PG")
