"""Kiểm tra bảo mật: auth bắt buộc, không tự nâng quyền, webhook ký bắt buộc."""
import hashlib, hmac, os, sys
os.environ.setdefault("AUTH_SECRET_KEY", "x" * 32)
os.environ.setdefault("GITHUB_WEBHOOK_SECRET", "y" * 32)
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_security.db"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

import pytest
from httpx import ASGITransport, AsyncClient
from main import app
from database.database import init_db


@pytest.fixture
async def client():
    await init_db()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
        yield c


@pytest.mark.parametrize("path", [
    "/api/history/prs", "/api/logs", "/api/queue/status", "/api/analytics/faq-and-stats",
    "/api/settings", "/api/sessions", "/api/settings/repositories",
])
async def test_data_endpoints_require_login(client, path):
    assert (await client.get(path)).status_code == 401


async def test_mock_endpoints_require_login(client):
    assert (await client.post("/api/review/mock-pr")).status_code == 401
    assert (await client.post("/api/queue/batch-mock")).status_code == 401


async def test_register_cannot_choose_admin_role(client):
    r = await client.post("/api/auth/register", json={
        "username": "evil_user", "full_name": "x", "password": "password123", "role": "security_lead"})
    assert r.status_code in (200, 409)
    if r.status_code == 200:
        assert r.json()["user"]["role"] == "developer"


async def test_webhook_rejects_missing_or_bad_signature(client):
    h = {"X-GitHub-Event": "pull_request"}
    assert (await client.post("/webhook/github", content=b"{}", headers=h)).status_code == 403
    bad = {**h, "X-Hub-Signature-256": "sha256=" + "0" * 64}
    assert (await client.post("/webhook/github", content=b"{}", headers=bad)).status_code == 403


async def test_webhook_accepts_valid_signature(client):
    body = b"{}"
    sig = "sha256=" + hmac.new(os.environ["GITHUB_WEBHOOK_SECRET"].encode(), body, hashlib.sha256).hexdigest()
    r = await client.post("/webhook/github", content=body,
                          headers={"X-GitHub-Event": "ping", "X-Hub-Signature-256": sig})
    assert r.status_code == 200


async def test_delete_pr_requires_login_and_cascades(client):
    assert (await client.delete("/api/history/issues/999999")).status_code == 401

    import uuid
    r = await client.post("/api/auth/register", json={
        "username": f"deleter_{uuid.uuid4().hex[:8]}", "full_name": "x", "password": "password123"})
    assert r.status_code == 200
    headers = {"Authorization": f"Bearer {r.json()['token']}"}

    assert (await client.delete("/api/history/issues/999999", headers=headers)).status_code == 404

    from database.database import AsyncSessionLocal
    from database import crud
    from database.models import Issue, User, GithubInstallation
    from sqlalchemy import select
    async with AsyncSessionLocal() as db:
        # user chỉ thấy repo mình sở hữu → gắn installation cho user này
        repo = f"isolation/delete-{uuid.uuid4().hex[:6]}"
        u = (await db.execute(select(User).where(User.username == r.json()["user"]["username"]))).scalar_one()
        db.add(GithubInstallation(installation_id=1, account_login=u.username,
                                  repo_full_name=repo))
        await db.commit()
        s = await crud.create_session(db, pr_number=9999, pr_title="Delete me",
                                      repo_name=repo)
        await crud.create_issue(db, s.id, {"issue_type": "logic", "severity": "low", "title": "x"})

    resp = await client.delete(f"/api/history/issues/{s.id}", headers=headers)
    assert resp.status_code == 200
    assert resp.json() == {"status": "deleted", "id": s.id}

    async with AsyncSessionLocal() as db:
        assert await crud.get_session(db, s.id) is None
        assert (await db.execute(select(Issue).where(Issue.session_id == s.id))).scalars().all() == []


def test_default_secrets_rejected():
    from config import Settings
    with pytest.raises(ValueError):
        Settings(AUTH_SECRET_KEY="devsecops-multiagent-secret-key-2026", GITHUB_WEBHOOK_SECRET="y" * 32)
