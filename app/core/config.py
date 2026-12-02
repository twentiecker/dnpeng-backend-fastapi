from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
import os

BASE_DIR = Path(__file__).resolve().parent.parent.parent
ENV_FILE = BASE_DIR / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ENV: str = "development"

    APP_NAME: str = "DNPENG Backend API"
    SECRET_KEY: str = "change-me"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 11520

    POSTGRES_SERVER: str = "localhost"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = "rayy19"
    POSTGRES_DB: str = "dnpeng_db"
    POSTGRES_PORT: str = "5432"

    DATABASE_URL_ENV: str = os.getenv("DATABASE_URL", "")
    BACKEND_CORS_ORIGINS: List[str] = ["*"]

    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8000

    BASE_PATH: str = "public/files"
    BASE_PATH_CPANEL: str = "/home/apidnpen/api-suplemen/public/files"
    ALLOWED_EXTENSIONS: List[str] = [
        ".pdf",
        ".xls",
        ".xlsx",
        ".ppt",
        ".pptx",
        ".doc",
        ".docx",
    ]

    @property
    def DATABASE_URL(self):
        if self.ENV != "production":
            return (
                "postgresql+psycopg2://postgres:rayy19@localhost:5432/dnpeng_db"
                "?sslmode=disable"
            )
        ssl_mode = (
            "disable"
            if self.POSTGRES_SERVER in ("localhost", "127.0.0.1")
            else "require"
        )
        return (
            f"postgresql+psycopg2://{self.POSTGRES_USER}:"
            f"{self.POSTGRES_PASSWORD}@{self.POSTGRES_SERVER}:"
            f"{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
            f"?sslmode={ssl_mode}"
        )


settings = Settings()
