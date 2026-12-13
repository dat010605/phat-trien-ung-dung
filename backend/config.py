"""
Cấu hình hệ thống Multi-Agent DevSecOps
"""
from pydantic import field_validator
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # ===== AI API =====
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # ===== GitHub =====
    GITHUB_TOKEN: str = ""
    GITHUB_WEBHOOK_SECRET: str  # bắt buộc, >= 16 ký tự
    GITHUB_REPO: str = ""  # "owner/repo-name"
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    GITHUB_REDIRECT_URI: str = "http://127.0.0.1:8000/api/auth/github/callback"

    # ===== GitHub App (multi-user, dynamic installation tokens) =====
    GITHUB_APP_ID: str = ""
    GITHUB_APP_SLUG: str = ""
    GITHUB_APP_PRIVATE_KEY_PATH: str = "./data/github-app.private-key.pem"

    # ===== Security / Auth =====
    AUTH_SECRET_KEY: str  # bắt buộc, >= 16 ký tự: openssl rand -hex 32
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = ""  # đặt để tự tạo tài khoản admin đầu tiên khi DB trống

    # ===== Database =====
    DATABASE_URL: str = "sqlite+aiosqlite:///./devsecops.db"

    # ===== Server =====
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    DEBUG: bool = False

    CORS_ORIGINS: str = "http://localhost:8000"  # nhiều domain: cách nhau bằng dấu phẩy

    # ===== Mock Mode =====
    MOCK_MODE: bool = False  # True = dùng dữ liệu giả lập, False = kết nối GitHub thật

    @field_validator("AUTH_SECRET_KEY", "GITHUB_WEBHOOK_SECRET")
    @classmethod
    def _strong_secret(cls, v):
        if len(v) < 16 or v in ("devsecops-secret-2024", "devsecops-multiagent-secret-key-2026"):
            raise ValueError("secret quá ngắn hoặc là giá trị mặc định cũ, hãy sinh mới bằng: openssl rand -hex 32")
        return v

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
