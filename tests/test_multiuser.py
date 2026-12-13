"""Kiểm thử multi-user: JWT GitHub App, quota tháng, cô lập dữ liệu theo repo."""
import os
import sys
import uuid
from datetime import datetime

os.environ.setdefault("AUTH_SECRET_KEY", "x" * 32)
os.environ.setdefault("GITHUB_WEBHOOK_SECRET", "y" * 32)
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_multiuser.db"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

import jwt
import pytest
from httpx import ASGITransport, AsyncClient

from main import app
from config import settings
from database.database import init_db, AsyncSessionLocal
from database import crud
from database.models import User, GithubInstallation


@pytest.fixture
async def client():
    await init_db()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        yield c


@pytest.fixture
async def db():
    await init_db()
    async with AsyncSessionLocal() as session:
        yield session


def test_github_app_jwt_rs256(tmp_path, monkeypatch):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key_path = tmp_path / "app.pem"
    key_path.write_bytes(key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ))
    monkeypatch.setattr(settings, "GITHUB_APP_ID", "123456")
    monkeypatch.setattr(settings, "GITHUB_APP_PRIVATE_KEY_PATH", str(key_path))

    from core import github_app_auth
    token = github_app_auth.create_app_jwt()
    decoded = jwt.decode(token, key.public_key(), algorithms=["RS256"])
    assert decoded["iss"] == "123456"
    assert decoded["exp"] - decoded["iat"] == 660


async def test_quota_resets_and_blocks(db):
    user = User(
        username=f"quota_{uuid.uuid4().hex[:8]}", full_name="q",
        password_hash="x", plan="free",
        monthly_scans_used=20, monthly_scan_limit=20,
        quota_reset_at=datetime.utcnow(),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    assert await crud.check_and_consume_quota(db, user) is False
    user.monthly_scans_used = 19
    await db.commit()
    assert await crud.check_and_consume_quota(db, user) is True
    assert user.monthly_scans_used == 20

    # Sang tháng mới: reset rồi cho phép quét lại
    user.quota_reset_at = datetime(2020, 1, 1)
    user.monthly_scans_used = 99
    await db.commit()
    assert await crud.check_and_consume_quota(db, user) is True
    assert user.monthly_scans_used == 1


async def test_allowed_repos_isolation(db):
    admin = User(username=f"admin_{uuid.uuid4().hex[:8]}", full_name="a",
                 password_hash="x", role="security_lead")
    dev = User(username=f"dev_{uuid.uuid4().hex[:8]}", full_name="d", password_hash="x")
    db.add_all([admin, dev])
    await db.commit()
    await db.refresh(admin)
    await db.refresh(dev)

    own_repo = f"{dev.username}/app-{uuid.uuid4().hex[:6]}"
    db.add_all([
        GithubInstallation(installation_id=42, account_login=dev.username, repo_full_name=own_repo),
        GithubInstallation(installation_id=43, account_login="someone-else",
                           repo_full_name=f"someone-else/repo-{uuid.uuid4().hex[:6]}"),
    ])
    await db.commit()

    assert await crud.allowed_repo_names(db, admin) is None
    assert await crud.allowed_repo_names(db, dev) == [own_repo]


async def test_api_hides_other_users_prs(client, db):
    user_a = f"ua_{uuid.uuid4().hex[:8]}"
    user_b = f"ub_{uuid.uuid4().hex[:8]}"
    r_a = await client.post("/api/auth/register", json={
        "username": user_a, "full_name": "A", "password": "password123"})
    r_b = await client.post("/api/auth/register", json={
        "username": user_b, "full_name": "B", "password": "password123"})
    assert r_a.status_code == 200 and r_b.status_code == 200

    repo_b = f"{user_b}/secret-{uuid.uuid4().hex[:6]}"
    db.add(GithubInstallation(installation_id=77, account_login=user_b, repo_full_name=repo_b))
    await db.commit()
    await crud.create_session(db, pr_number=1, pr_title="B private", repo_name=repo_b)

    h_a = {"Authorization": f"Bearer {r_a.json()['token']}"}
    h_b = {"Authorization": f"Bearer {r_b.json()['token']}"}
    data_a = (await client.get("/api/history/prs", headers=h_a)).json()
    data_b = (await client.get("/api/history/prs", headers=h_b)).json()

    assert data_a["total"] == 0
    assert data_b["total"] == 1
    assert data_b["items"][0]["repo_name"] == repo_b
