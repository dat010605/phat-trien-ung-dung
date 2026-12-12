"""
Git Comment Service — Tuần 9
────────────────────────────────────────────────────────────────────────────
Tự động POST Final Report Markdown lên Comment của Pull Request.

Hỗ trợ:
  - GitHub API v3 (PAT token)
  - GitLab API v4 (Personal Access Token)
  - Mock/Dry-run mode (không có token thật — an toàn để test local)

Log đầy đủ:
  - Mỗi HTTP request/response → week9_git_comment_and_db.log + terminal
  - Retry với exponential backoff (tối đa 3 lần)
  - Truncate body dài > 65000 ký tự (giới hạn GitHub)
"""
import time
import json
import os
import sys
from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime

import httpx  # đã có trong requirements.txt

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.week9_logger import w9logger

# ─────────────────────────────────────────────────────────────
#  Constants
# ─────────────────────────────────────────────────────────────
GITHUB_API_BASE  = "https://api.github.com"
GITLAB_API_BASE  = "https://gitlab.com/api/v4"
MAX_COMMENT_LEN  = 65000   # GitHub hard limit: 65536 chars
MAX_RETRIES      = 3
RETRY_BACKOFF    = 2.0     # seconds, doubles on each retry

MOCK_GITHUB_RESPONSE = {
    "id": 999_000_001,
    "html_url": "https://github.com/example/myapp/pull/42#issuecomment-999000001",
    "body": "...(report)...",
    "user": {"login": "devsecops-bot"},
    "created_at": "2026-10-25T14:00:00Z",
    "updated_at": "2026-10-25T14:00:00Z",
}


# ─────────────────────────────────────────────────────────────
#  Result type
# ─────────────────────────────────────────────────────────────
@dataclass
class CommentResult:
    success: bool
    platform: str                   # "github" | "gitlab" | "mock"
    comment_id: Optional[int] = None
    comment_url: Optional[str] = None
    http_status: Optional[int] = None
    error_message: Optional[str] = None
    is_dry_run: bool = False
    truncated: bool = False
    original_length: int = 0
    posted_length: int = 0
    elapsed_ms: float = 0.0
    posted_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())


# ─────────────────────────────────────────────────────────────
#  GitCommentService
# ─────────────────────────────────────────────────────────────
class GitCommentService:
    """
    Service đẩy Final Report Markdown lên PR comment.

    Usage:
        service = GitCommentService(
            platform="github",          # "github" | "gitlab"
            token="ghp_xxx...",         # None → dry-run mode
            repo="owner/repo-name",
            dry_run=False
        )
        result = await service.post_report(pr_number=42, report_markdown="# Report...")
    """

    def __init__(
        self,
        platform: str = "github",
        token: Optional[str] = None,
        repo: str = "",
        dry_run: bool = False,
        gitlab_project_id: Optional[int] = None,
    ):
        self.platform  = platform.lower()
        self.token     = token
        self.repo      = repo
        self.dry_run   = dry_run or not token
        self.gitlab_pid = gitlab_project_id

        mode = "DRY-RUN/MOCK" if self.dry_run else "LIVE"
        w9logger.info(
            f"GitCommentService init | platform={self.platform.upper()} | "
            f"repo={repo} | mode={mode} | token={'SET' if token else 'NOT SET'}"
        )

    # ── Public API ────────────────────────────────────────────

    async def post_report(
        self,
        pr_number: int,
        report_markdown: str,
        pr_title: str = "",
    ) -> CommentResult:
        """
        Đăng Final Report lên comment của Pull Request.

        Args:
            pr_number:       Số PR (e.g. 42)
            report_markdown: Nội dung Markdown từ FinalReportGenerator
            pr_title:        Tiêu đề PR (dùng cho log)

        Returns:
            CommentResult
        """
        w9logger.separator()
        w9logger.info(
            f"POST REPORT → PR #{pr_number} '{pr_title}' | "
            f"Nội dung: {len(report_markdown):,} ký tự"
        )

        # Truncate nếu cần
        original_len = len(report_markdown)
        body, truncated = self._prepare_body(report_markdown)
        if truncated:
            w9logger.warning(
                f"Report bị cắt ngắn từ {original_len:,} → {len(body):,} ký tự "
                f"(vượt giới hạn {MAX_COMMENT_LEN:,})"
            )

        # Dispatch theo platform
        if self.dry_run:
            return self._mock_post(pr_number, body, original_len, truncated)

        if self.platform == "gitlab":
            return await self._post_gitlab(pr_number, body, original_len, truncated)
        else:
            return await self._post_github(pr_number, body, original_len, truncated)

    async def delete_bot_comments(self, pr_number: int) -> int:
        """Xóa các comment cũ của bot trên PR (để tránh spam). Returns số comment đã xóa."""
        if self.dry_run:
            w9logger.info(f"[DRY-RUN] Giả lập xóa bot comments trên PR #{pr_number}")
            return 0

        if self.platform == "github":
            return await self._delete_github_bot_comments(pr_number)
        return 0

    async def check_connection(self) -> dict:
        """Kiểm tra kết nối API và trả về thông tin tài khoản."""
        if self.dry_run:
            return {"mode": "dry-run", "user": "mock-bot", "connected": True}

        try:
            if self.platform == "github":
                url = f"{GITHUB_API_BASE}/user"
                resp = await self._http_get(url)
                if resp.status_code == 200:
                    data = resp.json()
                    return {
                        "mode": "live",
                        "user": data.get("login"),
                        "connected": True,
                        "platform": "github",
                    }
        except Exception as e:
            return {"mode": "live", "connected": False, "error": str(e)}

        return {"mode": "live", "connected": False}

    # ── GitHub ────────────────────────────────────────────────

    async def _post_github(
        self, pr_number: int, body: str, original_len: int, truncated: bool
    ) -> CommentResult:
        url = f"{GITHUB_API_BASE}/repos/{self.repo}/issues/{pr_number}/comments"
        payload = {"body": body}

        w9logger.git_request("POST", url, headers=self._github_headers(), body=body[:200])

        start = time.time()
        resp_data = None
        status = 0

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                async with httpx.AsyncClient(timeout=30) as client:
                    resp = await client.post(
                        url,
                        headers=self._github_headers(),
                        json=payload,
                    )
                elapsed = (time.time() - start) * 1000
                status = resp.status_code
                try:
                    resp_data = resp.json()
                except Exception:
                    resp_data = {}

                w9logger.git_response(status, url, resp_data, elapsed)

                if 200 <= status < 300:
                    w9logger.success(
                        f"✅ GitHub comment posted | ID={resp_data.get('id')} | "
                        f"URL={resp_data.get('html_url')}"
                    )
                    return CommentResult(
                        success=True,
                        platform="github",
                        comment_id=resp_data.get("id"),
                        comment_url=resp_data.get("html_url"),
                        http_status=status,
                        truncated=truncated,
                        original_length=original_len,
                        posted_length=len(body),
                        elapsed_ms=elapsed,
                    )
                elif status == 403:
                    w9logger.error(f"GitHub 403 Forbidden — kiểm tra token permissions")
                    break
                elif status == 422:
                    w9logger.error(f"GitHub 422 Unprocessable — body quá dài hoặc PR đóng")
                    break
                elif status >= 500:
                    wait = RETRY_BACKOFF * (2 ** (attempt - 1))
                    w9logger.warning(f"GitHub 5xx (attempt {attempt}/{MAX_RETRIES}), retry in {wait}s")
                    time.sleep(wait)
                    continue
                else:
                    break

            except httpx.TimeoutException:
                w9logger.error(f"GitHub API timeout (attempt {attempt}/{MAX_RETRIES})")
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF * attempt)
            except Exception as e:
                w9logger.error(f"GitHub API error: {e}")
                break

        return CommentResult(
            success=False,
            platform="github",
            http_status=status,
            error_message=str(resp_data) if resp_data else "Unknown error",
            original_length=original_len,
            posted_length=len(body),
        )

    async def _delete_github_bot_comments(self, pr_number: int) -> int:
        """Xóa comments cũ của bot trên PR."""
        list_url = f"{GITHUB_API_BASE}/repos/{self.repo}/issues/{pr_number}/comments"
        w9logger.git_request("GET", list_url)

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.get(list_url, headers=self._github_headers())
            w9logger.git_response(resp.status_code, list_url)

            if resp.status_code != 200:
                return 0

            comments = resp.json()
            bot_comments = [
                c for c in comments
                if "devsecops" in c.get("body", "")[:100].lower()
                or c.get("user", {}).get("type") == "Bot"
            ]

            deleted = 0
            for c in bot_comments:
                del_url = f"{GITHUB_API_BASE}/repos/{self.repo}/issues/comments/{c['id']}"
                w9logger.git_request("DELETE", del_url)
                async with httpx.AsyncClient(timeout=30) as client:
                    dr = await client.delete(del_url, headers=self._github_headers())
                w9logger.git_response(dr.status_code, del_url)
                if dr.status_code == 204:
                    deleted += 1

            w9logger.info(f"Đã xóa {deleted} bot comment(s) cũ trên PR #{pr_number}")
            return deleted

        except Exception as e:
            w9logger.error(f"Lỗi khi xóa bot comments: {e}")
            return 0

    def _github_headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        }

    # ── GitLab ────────────────────────────────────────────────

    async def _post_gitlab(
        self, pr_number: int, body: str, original_len: int, truncated: bool
    ) -> CommentResult:
        """Post comment lên GitLab Merge Request."""
        project_id = self.gitlab_pid or self._encode_repo_path()
        url = f"{GITLAB_API_BASE}/projects/{project_id}/merge_requests/{pr_number}/notes"
        payload = {"body": body}

        headers = {
            "PRIVATE-TOKEN": self.token,
            "Content-Type": "application/json",
        }
        w9logger.git_request("POST", url, headers={"PRIVATE-TOKEN": "***"}, body=body[:200])

        start = time.time()
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(url, headers=headers, json=payload)
            elapsed = (time.time() - start) * 1000
            resp_data = resp.json()
            w9logger.git_response(resp.status_code, url, resp_data, elapsed)

            if 200 <= resp.status_code < 300:
                note_url = (
                    f"https://gitlab.com/{self.repo}/-/merge_requests/{pr_number}"
                    f"#note_{resp_data.get('id', '')}"
                )
                w9logger.success(f"GitLab note posted | ID={resp_data.get('id')}")
                return CommentResult(
                    success=True, platform="gitlab",
                    comment_id=resp_data.get("id"),
                    comment_url=note_url,
                    http_status=resp.status_code,
                    truncated=truncated,
                    original_length=original_len,
                    posted_length=len(body),
                    elapsed_ms=elapsed,
                )

        except Exception as e:
            w9logger.error(f"GitLab API error: {e}")

        return CommentResult(
            success=False, platform="gitlab",
            error_message="GitLab API request failed",
            original_length=original_len,
            posted_length=len(body),
        )

    def _encode_repo_path(self) -> str:
        """Encode repo path cho GitLab URL (thay / bằng %2F)."""
        return self.repo.replace("/", "%2F")

    # ── Mock ────────────────────────────────────────────────

    def _mock_post(
        self, pr_number: int, body: str, original_len: int, truncated: bool
    ) -> CommentResult:
        """Giả lập posting comment — không gọi API thật."""
        w9logger.separator()
        w9logger.git_request("POST [DRY-RUN]",
                              f"https://api.github.com/repos/{self.repo or 'example/myapp'}"
                              f"/issues/{pr_number}/comments")
        w9logger.info(f"  [DRY-RUN] Body length: {len(body):,} chars")
        w9logger.info(f"  [DRY-RUN] Preview (first 300 chars):")

        preview_lines = body[:300].split("\n")
        for line in preview_lines[:8]:
            w9logger.info(f"    {line}")

        # Simulate network delay
        time.sleep(0.1)

        mock_resp = {**MOCK_GITHUB_RESPONSE, "body": body[:100]}
        elapsed = 110.0  # simulated

        w9logger.git_response(201, "https://api.github.com (mock)", mock_resp, elapsed)
        w9logger.success(
            f"[DRY-RUN] Comment giả lập thành công | "
            f"ID={mock_resp['id']} | URL={mock_resp['html_url']}"
        )

        return CommentResult(
            success=True,
            platform="mock",
            comment_id=mock_resp["id"],
            comment_url=mock_resp["html_url"],
            http_status=201,
            is_dry_run=True,
            truncated=truncated,
            original_length=original_len,
            posted_length=len(body),
            elapsed_ms=elapsed,
        )

    # ── Helpers ────────────────────────────────────────────────

    def _prepare_body(self, markdown: str) -> tuple[str, bool]:
        """Truncate comment nếu vượt giới hạn GitHub."""
        if len(markdown) <= MAX_COMMENT_LEN:
            return markdown, False

        note = (
            "\n\n---\n"
            "> ⚠️ **Báo cáo đã bị cắt ngắn** do giới hạn ký tự GitHub. "
            "Xem đầy đủ tại file report trong repository.\n"
        )
        limit = MAX_COMMENT_LEN - len(note)
        return markdown[:limit] + note, True

    async def _http_get(self, url: str) -> httpx.Response:
        """Helper GET request có log."""
        w9logger.git_request("GET", url)
        async with httpx.AsyncClient(timeout=15) as client:
            return await client.get(url, headers=self._github_headers())
