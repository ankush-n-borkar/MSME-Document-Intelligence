import os
import secrets
from pathlib import Path
from psycopg.conninfo import make_conninfo
from pydantic import BaseModel, Field
from dotenv import load_dotenv

# Base project path (repository root)
ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
load_dotenv(ROOT_DIR / ".env")


def resolve_project_path(value: str) -> str:
    """Resolve relative storage paths from the repository root, not the launch directory."""
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = ROOT_DIR / path
    return str(path.resolve())


def get_env_list(key: str, default: list[str]) -> list[str]:
    val = os.getenv(key)
    if not val:
        return default
    return [item.strip() for item in val.split(",") if item.strip()]


class Settings(BaseModel):
    # Application
    APP_NAME: str = "AI-Powered Document Intelligence for MSMEs"
    APP_VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    DEBUG: bool = os.getenv("DEBUG", "false").lower() in ("true", "1", "yes")
    APP_HOST: str = os.getenv("APP_HOST", "0.0.0.0")
    APP_PORT: int = int(os.getenv("APP_PORT", "8000"))

    # CORS
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:5173")
    ALLOWED_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000"
    ]

    # Storage
    UPLOAD_DIR: str = resolve_project_path(
        os.getenv("UPLOAD_DIR", str(ROOT_DIR / "storage" / "uploads"))
    )
    MAX_FILE_SIZE_MB: int = int(os.getenv("MAX_FILE_SIZE_MB", "10"))
    ALLOWED_FILE_TYPES: set[str] = {"pdf", "jpg", "jpeg", "png", "tiff"}

    # PostgreSQL
    POSTGRES_HOST: str = Field(default_factory=lambda: os.getenv("POSTGRES_HOST", "localhost"))
    POSTGRES_PORT: int = Field(default_factory=lambda: int(os.getenv("POSTGRES_PORT", "5432")))
    POSTGRES_DB: str = Field(default_factory=lambda: os.getenv("POSTGRES_DB", "msme_document_intelligence"))
    POSTGRES_USER: str = Field(default_factory=lambda: os.getenv("POSTGRES_USER", "postgres"))
    POSTGRES_PASSWORD: str = Field(default_factory=lambda: os.getenv("POSTGRES_PASSWORD", "postgres"))
    POSTGRES_MIN_CONNECTIONS: int = 1
    POSTGRES_MAX_CONNECTIONS: int = 10

    # MongoDB
    MONGO_URI: str = Field(default_factory=lambda: os.getenv("MONGO_URI", "mongodb://localhost:27017"))
    MONGO_DB: str = Field(default_factory=lambda: os.getenv("MONGO_DB", "msme_document_intelligence_nosql"))

    # Authentication / JWT
    JWT_SECRET_KEY: str = Field(
        default_factory=lambda: os.getenv("JWT_SECRET_KEY") or secrets.token_urlsafe(48)
    )
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "480"))
    JWT_REMEMBER_EXPIRE_MINUTES: int = int(os.getenv("JWT_REMEMBER_EXPIRE_MINUTES", "10080"))

    @property
    def postgres_conn_str(self) -> str:
        """Build a safely escaped libpq conninfo string via psycopg.conninfo.make_conninfo."""
        return make_conninfo(
            host=self.POSTGRES_HOST,
            port=self.POSTGRES_PORT,
            dbname=self.POSTGRES_DB,
            user=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
        )


settings = Settings()
