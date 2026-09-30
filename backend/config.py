"""
Cấu hình hệ thống Multi-Agent DevSecOps
"""
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # ===== AI API =====
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-1.5-flash"

    # ===== GitHub =====
    GITHUB_TOKEN: str = ""
    GITHUB_WEBHOOK_SECRET: str = "devsecops-secret-2024"
    GITHUB_REPO: str = ""  # "owner/repo-name"

    # ===== Database =====
    DATABASE_URL: str = "sqlite+aiosqlite:///./devsecops.db"

    # ===== Server =====
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = True

    # ===== Mock Mode =====
    MOCK_MODE: bool = True  # True = dùng dữ liệu giả lập, False = kết nối GitHub thật

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
