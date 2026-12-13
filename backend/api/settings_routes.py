"""
Settings Routes - Quản lý cấu hình Repositories, Webhook, Personal Access Token (PAT) và AI Provider
"""
from fastapi import APIRouter, HTTPException, Body, Depends
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import json
import os
import time

from api.auth_routes import get_current_user_dep, require_security_lead
from config import settings
from database.models import User
from database.database import get_db
from database import crud
from sqlalchemy.ext.asyncio import AsyncSession

settings_router = APIRouter(prefix="/api/settings", tags=["Settings & Repositories"])

CONFIG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config")
CONFIG_FILE = os.path.join(CONFIG_DIR, "system_settings.json")

DEFAULT_SETTINGS = {
    "git": {
        "provider": "GitHub",
        "personal_access_token": "",
        "webhook_url": "http://localhost:8000/webhook/github",
        "webhook_secret": "my-secret-token",
        "auto_comment_pr": True
    },
    "ai": {
        "provider": "Google Gemini",
        "model": "gemini-3.5-flash-lite",
        "api_key_masked": "",
        "temperature": 0.2,
        "max_output_tokens": 4096
    },
    "sandbox": {
        "default_language": "python",
        "supported_languages": ["python", "nodejs"],
        "timeout_seconds": 30,
        "memory_limit_mb": 512,
        "enable_network_isolation": True
    },
    "repositories": []
}

def load_settings() -> Dict[str, Any]:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return DEFAULT_SETTINGS

def save_settings(data: Dict[str, Any]) -> bool:
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        return False

@settings_router.get("")
async def get_settings(current_user: User = Depends(get_current_user_dep)):
    """Lấy toàn bộ cấu hình hệ thống hiện tại (che PAT/webhook secret với non-admin)"""
    cfg = load_settings()
    if current_user.role != "security_lead":
        cfg = {**cfg, "git": {**(cfg.get("git") or {}),
                              "personal_access_token": "",
                              "webhook_secret": ""}}
    return {
        "status": "success",
        "settings": cfg
    }

@settings_router.post("")
async def update_settings(
    payload: Dict[str, Any] = Body(...),
    current_user: User = Depends(require_security_lead),
):
    """Cập nhật cấu hình hệ thống (PAT, Webhook Secret, AI Model, Sandbox) — Yêu cầu quyền Security Lead"""
    current = load_settings()
    # Merge updates
    for key, val in payload.items():
        if isinstance(val, dict) and key in current and isinstance(current[key], dict):
            current[key].update(val)
        else:
            current[key] = val
    
    saved = save_settings(current)
    if not saved:
        raise HTTPException(status_code=500, detail="Không thể lưu file cấu hình hệ thống.")
    return {
        "status": "success",
        "message": f"Đã lưu cấu hình hệ thống thành công (bởi {current_user.username})!",
        "settings": current
    }

@settings_router.get("/repositories")
async def list_repositories(current_user: User = Depends(get_current_user_dep)):
    """Lấy danh sách các Repository đang được theo dõi (user chỉ thấy repo của mình)"""
    cfg = load_settings()
    repos = cfg.get("repositories", [])
    if current_user.role != "security_lead":
        repos = [r for r in repos if r.get("owner") == current_user.username]
    return {
        "status": "success",
        "repositories": repos
    }


@settings_router.get("/installations")
async def list_my_installations(db: AsyncSession = Depends(get_db),
                                current_user: User = Depends(get_current_user_dep)):
    """Danh sách repo người dùng hiện tại đã cài GitHub App (xem được review)."""
    allowed = await crud.allowed_repo_names(db, current_user)
    if allowed is None:  # admin
        rows = await crud.list_installations(db)
    else:
        rows = await crud.list_installations(db, account_login=current_user.username)
    return {
        "status": "success",
        "install_app_url": f"https://github.com/apps/{settings.GITHUB_APP_SLUG}/installations/new" if settings.GITHUB_APP_SLUG else "",
        "items": [
            {
                "repo_full_name": r.repo_full_name,
                "account_login": r.account_login,
                "installation_id": r.installation_id,
                "is_active": r.is_active,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
        "allowed_repos": allowed,
    }

class AddRepoRequest(BaseModel):
    name: str
    branch: str = "main"
    auto_scan: bool = True

@settings_router.post("/repositories")
async def add_repository(
    req: AddRepoRequest,
    current_user: User = Depends(get_current_user_dep),
):
    """Thêm Repository thật vào danh sách theo dõi của hệ thống"""
    repo_name = req.name.strip()
    if "/" not in repo_name:
        raise HTTPException(status_code=400, detail="Tên repository phải có định dạng 'owner/repo-name'.")
    cfg = load_settings()
    repos = cfg.get("repositories", [])
    if any(r.get("name", "").lower() == repo_name.lower() for r in repos):
        raise HTTPException(status_code=409, detail="Repository này đã tồn tại trong danh sách.")
    new_repo = {
        "id": f"repo-{int(time.time())}",
        "name": repo_name,
        "branch": req.branch.strip() or "main",
        "auto_scan": req.auto_scan,
        "owner": current_user.username,
        "last_scan": "Chưa quét",
        "total_prs": 0,
        "health_status": "Clean",
    }
    repos.insert(0, new_repo)
    cfg["repositories"] = repos
    save_settings(cfg)
    return {
        "status": "success",
        "message": f"Đã thêm repository {repo_name}!",
        "repository": new_repo,
    }

@settings_router.post("/repositories/{repo_id}/toggle")
async def toggle_repo_scan(
    repo_id: str,
    current_user: User = Depends(get_current_user_dep),
):
    """Bật / Tắt tính năng tự động quét Webhook cho một Repository cụ thể"""
    cfg = load_settings()
    repos = cfg.get("repositories", [])
    found = False
    new_state = False
    for r in repos:
        if r.get("id") == repo_id or r.get("name") == repo_id:
            r["auto_scan"] = not r.get("auto_scan", False)
            new_state = r["auto_scan"]
            found = True
            break
    
    if not found:
        raise HTTPException(status_code=404, detail="Không tìm thấy repository.")
    
    save_settings(cfg)
    return {
        "status": "success",
        "message": f"Đã {'bật' if new_state else 'tắt'} tự động quét cho repository.",
        "auto_scan": new_state
    }
