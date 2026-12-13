# -*- coding: utf-8 -*-
"""
GitHub App authentication — token động theo từng installation.
- App JWT (RS256) ký bằng App ID + private key
- installation_access_token cache trong RAM theo expires_at
"""
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Tuple

import httpx
import jwt

from config import settings

BASE_URL = "https://api.github.com"

# installation_id -> (token, expires_at)
_token_cache: Dict[int, Tuple[str, datetime]] = {}


def is_configured() -> bool:
    return bool(settings.GITHUB_APP_ID) and os.path.exists(settings.GITHUB_APP_PRIVATE_KEY_PATH)


def _load_private_key() -> str:
    with open(settings.GITHUB_APP_PRIVATE_KEY_PATH, "r", encoding="utf-8") as f:
        return f.read()


def create_app_jwt() -> str:
    """JWT của GitHub App, hạn 10 phút (GitHub yêu cầu exp <= 10 phút)."""
    now = int(time.time())
    payload = {"iat": now - 60, "exp": now + 600, "iss": settings.GITHUB_APP_ID}
    return jwt.encode(payload, _load_private_key(), algorithm="RS256")


async def get_repo_installation_id(repo_full_name: str) -> Optional[int]:
    """
    Hỏi GitHub App API installation nào đã cài cho repo.
    Dùng khi webhook/task thiếu installation_id và DB chưa đồng bộ.
    """
    if not is_configured() or not repo_full_name:
        return None
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(
                f"{BASE_URL}/repos/{repo_full_name}/installation",
                headers={
                    "Authorization": f"Bearer {create_app_jwt()}",
                    "Accept": "application/vnd.github+json",
                },
            )
        if resp.status_code != 200:
            return None
        return resp.json().get("id")
    except Exception:
        return None


async def get_installation_token(installation_id: int) -> Optional[str]:
    """Xin token cho installation, trả None nếu GitHub từ chối / App chưa cấu hình."""
    if not is_configured():
        return None

    cached = _token_cache.get(installation_id)
    if cached and cached[1] > datetime.now(timezone.utc) + timedelta(minutes=1):
        return cached[0]

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                f"{BASE_URL}/app/installations/{installation_id}/access_tokens",
                headers={
                    "Authorization": f"Bearer {create_app_jwt()}",
                    "Accept": "application/vnd.github+json",
                },
            )
        if resp.status_code != 201:
            return None
        data = resp.json()
        token = data.get("token")
        if not token:
            return None
        try:
            expires_at = datetime.fromisoformat(data["expires_at"].replace("Z", "+00:00"))
        except Exception:
            expires_at = datetime.now(timezone.utc) + timedelta(minutes=50)
        _token_cache[installation_id] = (token, expires_at)
        return token
    except Exception:
        return None
