# -*- coding: utf-8 -*-
"""
GitLab Client — Tuần 9
════════════════════════════════════════════════════════════════════════════
Giao tiếp với GitLab REST API v4:
  - POST note/comment lên Merge Request
  - GET thông tin MR (tương đương PR trên GitHub)
  - Xóa notes cũ của bot

Hỗ trợ cả token thật và dry-run mode.
Log đầy đủ: mọi HTTP request/response → week9_git_comment_and_db.log + terminal
"""
import time
import json
import os
import sys
from typing import Optional

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.week9_logger import w9logger

GITLAB_API_BASE = "https://gitlab.com/api/v4"
MAX_RETRIES     = 3
RETRY_BACKOFF   = 2.0


class GitLabClient:
    """
    Client giao tiếp với GitLab REST API v4.

    Usage:
        client = GitLabClient(token="glpat-xxx...", project_id=123)
        # Hoặc dùng namespace path:
        client = GitLabClient(token="...", namespace="owner/repo")
    """

    def __init__(
        self,
        token: Optional[str] = None,
        project_id: Optional[int] = None,
        namespace: Optional[str] = None,   # "owner/repo-name"
        dry_run: bool = False,
    ):
        self.token      = token
        self.project_id = project_id
        self.namespace  = namespace
        self.dry_run    = dry_run or not token

        # GitLab dùng URL-encoded path khi không có project_id số
        if namespace and not project_id:
            self._project_ref = namespace.replace("/", "%2F")
        elif project_id:
            self._project_ref = str(project_id)
        else:
            self._project_ref = ""

        mode = "DRY-RUN" if self.dry_run else "LIVE"
        w9logger.info(
            f"GitLabClient init | project={self._project_ref} | "
            f"mode={mode} | token={'SET' if token else 'NOT SET'}"
        )

    # ── Headers ──────────────────────────────────────────────

    def _headers(self) -> dict:
        return {
            "PRIVATE-TOKEN": self.token or "mock-token",
            "Content-Type":  "application/json",
        }

    def _safe_headers(self) -> dict:
        """Headers với token được che khuất để log."""
        return {"PRIVATE-TOKEN": "***", "Content-Type": "application/json"}

    # ── Public API ────────────────────────────────────────────

    async def post_mr_note(self, mr_iid: int, body: str) -> dict:
        """
        Đăng note (comment) lên Merge Request.

        Args:
            mr_iid: Internal ID của Merge Request (không phải global ID)
            body:   Nội dung Markdown

        Returns:
            dict: { success, note_id, note_url, http_status, elapsed_ms, error }
        """
        if self.dry_run:
            return self._mock_post_note(mr_iid, body)

        url     = f"{GITLAB_API_BASE}/projects/{self._project_ref}/merge_requests/{mr_iid}/notes"
        payload = {"body": body}

        w9logger.git_request("POST", url, headers=self._safe_headers(), body=body[:200])

        start  = time.time()
        status = 0
        data   = {}

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                async with httpx.AsyncClient(timeout=30) as client:
                    resp = await client.post(url, headers=self._headers(), json=payload)

                elapsed = (time.time() - start) * 1000
                status  = resp.status_code
                try:
                    data = resp.json()
                except Exception:
                    data = {}

                w9logger.git_response(status, url, data, elapsed)

                if 200 <= status < 300:
                    note_id  = data.get("id")
                    note_url = (
                        f"https://gitlab.com/{self.namespace}/-/merge_requests/{mr_iid}"
                        f"#note_{note_id}"
                        if self.namespace else ""
                    )
                    w9logger.success(
                        f"✅ GitLab note posted | ID={note_id} | MR !{mr_iid}"
                    )
                    return {
                        "success":    True,
                        "note_id":    note_id,
                        "note_url":   note_url,
                        "http_status": status,
                        "elapsed_ms": elapsed,
                        "error":      None,
                    }

                if status in (401, 403, 404):
                    w9logger.error(f"GitLab HTTP {status} — kiểm tra token và project path")
                    break

                if status >= 500 and attempt < MAX_RETRIES:
                    wait = RETRY_BACKOFF * (2 ** (attempt - 1))
                    w9logger.warning(f"GitLab 5xx, retry {attempt}/{MAX_RETRIES} sau {wait}s")
                    time.sleep(wait)
                    continue

                break

            except httpx.TimeoutException:
                w9logger.error(f"GitLab API timeout (attempt {attempt}/{MAX_RETRIES})")
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF * attempt)
            except Exception as e:
                w9logger.error(f"GitLab API error: {e}")
                break

        return {
            "success":     False,
            "note_id":     None,
            "note_url":    None,
            "http_status": status,
            "elapsed_ms":  (time.time() - start) * 1000,
            "error":       str(data) if data else "Unknown error",
        }

    async def get_merge_request(self, mr_iid: int) -> Optional[dict]:
        """Lấy thông tin Merge Request."""
        if self.dry_run:
            return {
                "iid": mr_iid,
                "title": f"Mock MR !{mr_iid}",
                "web_url": f"https://gitlab.com/{self.namespace}/-/merge_requests/{mr_iid}",
                "state": "opened",
                "author": {"username": "mock-author"},
            }

        url = f"{GITLAB_API_BASE}/projects/{self._project_ref}/merge_requests/{mr_iid}"
        w9logger.git_request("GET", url)
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                resp = await client.get(url, headers=self._headers())
            w9logger.git_response(resp.status_code, url, elapsed_ms=0)
            if resp.status_code == 200:
                return resp.json()
        except Exception as e:
            w9logger.error(f"GitLab GET MR error: {e}")
        return None

    async def check_connection(self) -> dict:
        """Kiểm tra kết nối và token hợp lệ."""
        if self.dry_run:
            return {"mode": "dry-run", "user": "mock-bot", "connected": True}

        url = f"{GITLAB_API_BASE}/user"
        w9logger.git_request("GET", url, headers=self._safe_headers())
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(url, headers=self._headers())
            w9logger.git_response(resp.status_code, url)
            if resp.status_code == 200:
                user = resp.json()
                return {
                    "mode":      "live",
                    "user":      user.get("username"),
                    "name":      user.get("name"),
                    "connected": True,
                    "platform":  "gitlab",
                }
        except Exception as e:
            return {"mode": "live", "connected": False, "error": str(e)}

        return {"mode": "live", "connected": False}

    # ── Mock ──────────────────────────────────────────────────

    def _mock_post_note(self, mr_iid: int, body: str) -> dict:
        """Giả lập post note — không gọi API thật."""
        url = (
            f"https://gitlab.com/{self.namespace or 'example/repo'}"
            f"/-/merge_requests/{mr_iid}/notes"
        )
        w9logger.git_request("POST [DRY-RUN]", url)
        w9logger.info(f"  [DRY-RUN] Body: {len(body):,} chars")
        time.sleep(0.08)

        note_id  = 888_000_001
        note_url = (
            f"https://gitlab.com/{self.namespace or 'example/repo'}"
            f"/-/merge_requests/{mr_iid}#note_{note_id}"
        )
        mock_data = {"id": note_id, "web_url": note_url}
        w9logger.git_response(201, f"{GITLAB_API_BASE} (mock)", mock_data, 80.0)
        w9logger.success(
            f"[DRY-RUN] GitLab note giả lập | ID={note_id} | URL={note_url}"
        )
        return {
            "success":     True,
            "note_id":     note_id,
            "note_url":    note_url,
            "http_status": 201,
            "elapsed_ms":  80.0,
            "error":       None,
        }
