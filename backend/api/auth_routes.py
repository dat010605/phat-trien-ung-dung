"""
Authentication & RBAC Routes (Production-Ready)
- Đăng ký & Đăng nhập tài khoản lưu trong SQL Database (PBKDF2-HMAC-SHA256)
- Xác thực Token ký số HMAC-SHA256 (Bearer Token)
- Đăng nhập thật bằng GitHub (GitHub OAuth2 Flow & GitHub Personal Access Token API)
"""
from datetime import datetime, timedelta
import base64
import hashlib
import hmac
import json
import secrets
from typing import Optional, Dict, Any

import httpx
import time
from collections import defaultdict, deque
from fastapi import Request, APIRouter, Depends, Header, HTTPException, Query, Body
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.database import get_db
from database.models import User

auth_router = APIRouter(prefix="/api/auth", tags=["Authentication & RBAC"])


# ─────────────────────────────────────────────────────────────
#  Password Hashing & Token Utilities
# ─────────────────────────────────────────────────────────────
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: Optional[str]) -> bool:
    if not stored_hash or "$" not in stored_hash:
        return False
    try:
        salt, expected_hex = stored_hash.split("$", 1)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_access_token(user: User, expires_days: int = 7) -> str:
    payload = {
        "uid": user.id,
        "sub": user.username,
        "role": user.role,
        "exp": int((datetime.utcnow() + timedelta(days=expires_days)).timestamp()),
    }
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(
        settings.AUTH_SECRET_KEY.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{payload_b64}.{_b64url_encode(sig)}"


def verify_access_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        if "." not in token:
            return None
        payload_b64, sig_b64 = token.split(".", 1)
        expected_sig = hmac.new(
            settings.AUTH_SECRET_KEY.encode("utf-8"),
            payload_b64.encode("ascii"),
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(_b64url_encode(expected_sig), sig_b64):
            return None
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
        if payload.get("exp", 0) < int(datetime.utcnow().timestamp()):
            return None
        return payload
    except Exception:
        return None


def serialize_user(user: User) -> Dict[str, Any]:
    is_admin = user.role == "security_lead"
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "badge": user.badge or ("Security Lead / Admin" if is_admin else "Developer"),
        "avatar": user.avatar or f"https://api.dicebear.com/7.x/bottts/svg?seed={user.username}&backgroundColor=1f2937",
        "github_username": user.github_username,
        "github_connected": bool(user.github_id or user.github_username),
        "plan": user.plan or "free",
        "monthly_scans_used": user.monthly_scans_used or 0,
        "monthly_scan_limit": user.monthly_scan_limit or 20,
        "github_app_slug": settings.GITHUB_APP_SLUG,
        "github_app_configured": bool(settings.GITHUB_APP_SLUG and settings.GITHUB_APP_ID),
        "can_edit_settings": is_admin,
        "can_view_all_prs": is_admin,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
    }


async def ensure_seed_users(db: AsyncSession):
    """Tạo admin đầu tiên từ ADMIN_USERNAME/ADMIN_PASSWORD nếu DB chưa có user."""
    if not settings.ADMIN_PASSWORD:
        return
    res = await db.execute(select(User.id).limit(1))
    if res.scalar_one_or_none() is not None:
        return
    db.add(User(
        username=settings.ADMIN_USERNAME,
        full_name="Administrator",
        password_hash=hash_password(settings.ADMIN_PASSWORD),
        role="security_lead",
        badge="Security Lead / Admin",
    ))
    await db.commit()


# ─────────────────────────────────────────────────────────────
#  FastAPI Dependencies for Auth & RBAC
# ─────────────────────────────────────────────────────────────
# shortcut: giới hạn trong RAM từng process, đủ cho 1 worker; dùng Redis/slowapi khi scale nhiều instance
_hits = defaultdict(deque)


def rate_limit(request: Request):
    """Tối đa 10 lần/phút/IP cho login, register, github-pat (chống brute-force)."""
    ip = request.client.host if request.client else "?"
    q, now = _hits[ip], time.time()
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= 10:
        raise HTTPException(status_code=429, detail="Quá nhiều lần thử. Vui lòng đợi 1 phút.")
    q.append(now)


async def get_current_user_dep(
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Chưa đăng nhập. Vui lòng đăng nhập để thực hiện thao tác này.")
    token = authorization.replace("Bearer ", "", 1).strip()
    payload = verify_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")

    res = await db.execute(select(User).where(User.id == payload["uid"]))
    user = res.scalar_one_or_none()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="Tài khoản không tồn tại hoặc đã bị vô hiệu hóa.")
    return user


async def require_security_lead(current_user: User = Depends(get_current_user_dep)) -> User:
    if current_user.role != "security_lead":
        raise HTTPException(
            status_code=403,
            detail="Không đủ quyền (403 Forbidden): Chỉ Security Lead / Admin mới được phép thay đổi cấu hình hệ thống.",
        )
    return current_user


# ─────────────────────────────────────────────────────────────
#  Schemas
# ─────────────────────────────────────────────────────────────
class RegisterRequest(BaseModel):
    username: str
    email: Optional[str] = None
    full_name: str
    password: str


class LoginRequest(BaseModel):
    username: str
    password: str


class GitHubPATRequest(BaseModel):
    token: str


# ─────────────────────────────────────────────────────────────
#  Endpoints
# ─────────────────────────────────────────────────────────────
@auth_router.post("/register", dependencies=[Depends(rate_limit)])
async def register(req: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Đăng ký tài khoản mới và lưu vào SQL Database."""
    await ensure_seed_users(db)

    username = req.username.strip()
    if len(username) < 3:
        raise HTTPException(status_code=400, detail="Tên đăng nhập phải có ít nhất 3 ký tự.")
    if len(req.password) < 8:
        raise HTTPException(status_code=400, detail="Mật khẩu phải có ít nhất 8 ký tự.")

    email = req.email.strip() if req.email and req.email.strip() else None
    role = "developer"  # admin chỉ tạo qua ADMIN_PASSWORD, không cho tự chọn quyền

    existing_q = select(User).where(User.username == username)
    if email:
        existing_q = select(User).where(or_(User.username == username, User.email == email))
    existing = (await db.execute(existing_q)).scalar_one_or_none()
    if existing:
        raise HTTPException(status_code=409, detail="Tên đăng nhập hoặc Email đã tồn tại trong hệ thống.")

    new_user = User(
        username=username,
        email=email,
        full_name=req.full_name.strip() or username,
        password_hash=hash_password(req.password),
        role=role,
        badge="Security Lead / Admin" if role == "security_lead" else "Developer",
        avatar=f"https://api.dicebear.com/7.x/bottts/svg?seed={username}&backgroundColor=1f2937",
        last_login_at=datetime.utcnow(),
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    token = create_access_token(new_user)
    return {
        "status": "success",
        "message": f"Đăng ký thành công tài khoản {new_user.username}!",
        "token": token,
        "user": serialize_user(new_user),
    }


@auth_router.post("/login", dependencies=[Depends(rate_limit)])
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Đăng nhập thật bằng username/email và mật khẩu đã băm trong SQL Database."""
    await ensure_seed_users(db)

    identifier = req.username.strip()
    res = await db.execute(
        select(User).where(or_(User.username == identifier, User.email == identifier))
    )
    user = res.scalar_one_or_none()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Sai tên đăng nhập hoặc mật khẩu.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Tài khoản đã bị khóa.")

    user.last_login_at = datetime.utcnow()
    await db.commit()
    await db.refresh(user)

    token = create_access_token(user)
    return {
        "status": "success",
        "message": f"Đăng nhập thành công ({user.full_name})",
        "token": token,
        "user": serialize_user(user),
    }


@auth_router.get("/me")
async def get_me(current_user: User = Depends(get_current_user_dep)):
    """Lấy thông tin người dùng hiện tại từ Bearer Token thật."""
    return {
        "status": "success",
        "user": serialize_user(current_user),
    }


@auth_router.post("/logout")
async def logout():
    """Đăng xuất phiên làm việc hiện tại."""
    return {"status": "success", "message": "Đã đăng xuất thành công."}


# ─────────────────────────────────────────────────────────────
#  Real GitHub Authentication (OAuth2 + Personal Access Token)
# ─────────────────────────────────────────────────────────────
async def _upsert_github_user(
    db: AsyncSession,
    gh_profile: Dict[str, Any],
    gh_token: str,
    gh_email: Optional[str] = None,
) -> User:
    gh_id = str(gh_profile["id"])
    gh_login = gh_profile["login"]
    full_name = gh_profile.get("name") or gh_login
    avatar = gh_profile.get("avatar_url")
    email = gh_email or gh_profile.get("email")

    res = await db.execute(
        select(User).where(or_(User.github_id == gh_id, User.username == gh_login))
    )
    user = res.scalar_one_or_none()
    if user:
        user.github_id = gh_id
        user.github_username = gh_login
        user.github_access_token = gh_token
        user.full_name = full_name
        if avatar:
            user.avatar = avatar
        if email and not user.email:
            user.email = email
        user.last_login_at = datetime.utcnow()
    else:
        role = "developer"  # không tin role do client gửi
        user = User(
            username=gh_login,
            email=email,
            full_name=full_name,
            role=role,
            badge="GitHub Verified • " + ("Security Lead" if role == "security_lead" else "Developer"),
            avatar=avatar,
            github_id=gh_id,
            github_username=gh_login,
            github_access_token=gh_token,
            plan="free",
            monthly_scans_used=0,
            monthly_scan_limit=20,
            last_login_at=datetime.utcnow(),
        )
        db.add(user)

    await db.commit()
    await db.refresh(user)
    return user


async def _sync_github_repos_to_settings(gh_token: str, owner_username: str) -> int:
    """Lấy danh sách repository thật từ GitHub API của người dùng và cập nhật vào cấu hình."""
    try:
        from api.settings_routes import load_settings, save_settings

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                "https://api.github.com/user/repos?per_page=8&sort=updated",
                headers={
                    "Authorization": f"Bearer {gh_token}",
                    "Accept": "application/vnd.github+json",
                },
            )
            if resp.status_code != 200:
                return 0
            gh_repos = resp.json()

        cfg = load_settings()
        existing_map = {r["name"]: r for r in cfg.get("repositories", [])}
        synced = 0
        for gr in gh_repos:
            full_name = gr.get("full_name")
            if not full_name:
                continue
            if full_name not in existing_map:
                existing_map[full_name] = {
                    "id": f"gh-{gr['id']}",
                    "name": full_name,
                    "branch": gr.get("default_branch", "main"),
                    "auto_scan": True,
                    "owner": owner_username,
                    "last_scan": "Chưa quét",
                    "total_prs": 0,
                    "health_status": "Clean",
                }
                synced += 1
        cfg["repositories"] = list(existing_map.values())
        save_settings(cfg)
        return synced
    except Exception:
        return 0


@auth_router.get("/github/config")
async def github_oauth_config():
    """Kiểm tra xem Server đã cấu hình GitHub OAuth App (Client ID/Secret) chưa."""
    configured = bool(settings.GITHUB_CLIENT_ID and settings.GITHUB_CLIENT_SECRET)
    return {
        "oauth_configured": configured,
        "app_slug": settings.GITHUB_APP_SLUG,
        "app_configured": bool(settings.GITHUB_APP_SLUG and settings.GITHUB_APP_ID),
        "redirect_uri": settings.GITHUB_REDIRECT_URI,
    }


@auth_router.get("/github/login")
async def github_oauth_login():
    """Chuyển hướng người dùng sang trang đăng nhập OAuth2 chính thức của GitHub."""
    if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
        raise HTTPException(
            status_code=400,
            detail="Chưa cấu hình GITHUB_CLIENT_ID và GITHUB_CLIENT_SECRET trong .env. Hãy dùng đăng nhập bằng GitHub Personal Access Token (PAT) hoặc thêm OAuth App vào .env.",
        )
    url = (
        f"https://github.com/login/oauth/authorize"
        f"?client_id={settings.GITHUB_CLIENT_ID}"
        f"&redirect_uri={settings.GITHUB_REDIRECT_URI}"
        f"&scope=read:user%20user:email%20repo"
    )
    return RedirectResponse(url=url)


@auth_router.get("/github/callback")
async def github_oauth_callback(code: str = Query(...), db: AsyncSession = Depends(get_db)):
    """Callback nhận OAuth code từ GitHub, đổi lấy access_token thật và đăng nhập user."""
    if not settings.GITHUB_CLIENT_ID or not settings.GITHUB_CLIENT_SECRET:
        raise HTTPException(status_code=400, detail="GitHub OAuth App chưa được cấu hình.")

    await ensure_seed_users(db)

    async with httpx.AsyncClient(timeout=15.0) as client:
        token_resp = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
                "redirect_uri": settings.GITHUB_REDIRECT_URI,
            },
        )
        token_data = token_resp.json()
        gh_token = token_data.get("access_token")
        if not gh_token:
            raise HTTPException(status_code=401, detail=f"GitHub OAuth thất bại: {token_data.get('error_description', 'Invalid code')}")

        user_resp = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {gh_token}", "Accept": "application/vnd.github+json"},
        )
        if user_resp.status_code != 200:
            raise HTTPException(status_code=401, detail="Không thể lấy thông tin tài khoản từ GitHub API.")
        gh_profile = user_resp.json()

        gh_email = gh_profile.get("email")
        if not gh_email:
            email_resp = await client.get(
                "https://api.github.com/user/emails",
                headers={"Authorization": f"Bearer {gh_token}", "Accept": "application/vnd.github+json"},
            )
            if email_resp.status_code == 200:
                emails = email_resp.json()
                primary = next((e["email"] for e in emails if e.get("primary")), None)
                gh_email = primary or (emails[0]["email"] if emails else None)

    user = await _upsert_github_user(db, gh_profile, gh_token, gh_email=gh_email)
    await _sync_github_repos_to_settings(gh_token, user.username)
    app_token = create_access_token(user)
    return RedirectResponse(url=f"/?auth_token={app_token}")


@auth_router.post("/github-pat", dependencies=[Depends(rate_limit)])
async def login_with_github_pat(req: GitHubPATRequest, db: AsyncSession = Depends(get_db)):
    """
    Đăng nhập thật bằng GitHub Personal Access Token (ghp_... / github_pat_...).
    Gọi trực tiếp https://api.github.com/user để xác thực danh tính và đồng bộ repository thật.
    """
    await ensure_seed_users(db)

    gh_token = req.token.strip()
    if not gh_token:
        raise HTTPException(status_code=400, detail="Vui lòng nhập GitHub Personal Access Token.")

    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            user_resp = await client.get(
                "https://api.github.com/user",
                headers={
                    "Authorization": f"Bearer {gh_token}",
                    "Accept": "application/vnd.github+json",
                },
            )
        except httpx.RequestError as exc:
            raise HTTPException(status_code=503, detail=f"Không thể kết nối tới GitHub API: {exc}")

    if user_resp.status_code != 200:
        raise HTTPException(
            status_code=401,
            detail="GitHub Token không hợp lệ, đã hết hạn hoặc bị thu hồi.",
        )

    gh_profile = user_resp.json()
    user = await _upsert_github_user(
        db,
        gh_profile,
        gh_token,
    )
    synced_count = await _sync_github_repos_to_settings(gh_token, user.username)
    app_token = create_access_token(user)

    return {
        "status": "success",
        "message": f"Đã xác thực GitHub thành công (@{user.github_username})! Đã đồng bộ {synced_count} repository mới.",
        "token": app_token,
        "synced_repos": synced_count,
        "user": serialize_user(user),
    }
