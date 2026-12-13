"""
GitHub Client - Module giao tiếp với GitHub REST API
Tuần 5: Kết nối thực tế với GitHub để lấy diff và post comment

Chức năng:
  1. Lấy danh sách files thay đổi trong PR
  2. Lấy nội dung code diff đầy đủ
  3. Post review comment lên Pull Request
  4. Lấy thông tin chi tiết về PR
"""
import hmac
import hashlib
import base64
import requests
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import settings


class GitHubClient:
    """
    Client giao tiếp với GitHub REST API v3.

    Tuần 5: Thay thế mock data bằng API call thật khi MOCK_MODE=False
    """

    BASE_URL = "https://api.github.com"

    def __init__(self, token: str = None, repo: str = None):
        self.token = token or settings.GITHUB_TOKEN
        self.repo = repo or settings.GITHUB_REPO  # "owner/repo-name"
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json",
        })

    # ==========================================================================
    # PHẦN 1: Lấy thông tin Pull Request
    # ==========================================================================

    def get_pull_request(self, pr_number: int) -> dict:
        """
        Lấy thông tin chi tiết của một Pull Request.

        Returns:
            dict: { number, title, url, author, base_branch, head_branch,
                    head_sha, additions, deletions, changed_files }
        """
        url = f"{self.BASE_URL}/repos/{self.repo}/pulls/{pr_number}"
        resp = self.session.get(url, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        return {
            "number": data["number"],
            "title": data["title"],
            "url": data["html_url"],
            "author": data["user"]["login"],
            "repo": self.repo,
            "base_branch": data["base"]["ref"],
            "head_branch": data["head"]["ref"],
            "head_sha": data["head"]["sha"],
            "additions": data.get("additions", 0),
            "deletions": data.get("deletions", 0),
            "changed_files": data.get("changed_files", 0),
            "body": data.get("body", ""),
            "labels": [lb["name"] for lb in data.get("labels", [])],
            "state": data.get("state", "open"),
        }

    # ==========================================================================
    # PHẦN 2: Lấy Code Diff từ PR
    # ==========================================================================

    def get_pr_files(self, pr_number: int) -> list[dict]:
        """
        Lấy danh sách files thay đổi trong PR (kèm patch/diff).

        Returns:
            List[dict]: mỗi phần tử gồm { filename, status, additions,
                        deletions, patch (code diff) }
        """
        url = f"{self.BASE_URL}/repos/{self.repo}/pulls/{pr_number}/files"
        all_files = []
        page = 1

        while True:
            resp = self.session.get(url, params={"per_page": 100, "page": page}, timeout=30)
            resp.raise_for_status()
            files = resp.json()
            if not files:
                break
            all_files.extend(files)
            if len(files) < 100:
                break
            page += 1

        return [
            {
                "filename": f.get("filename", ""),
                "status": f.get("status", "modified"),   # added/modified/removed/renamed
                "additions": f.get("additions", 0),
                "deletions": f.get("deletions", 0),
                "patch": f.get("patch", ""),             # Git diff patch text
            }
            for f in all_files
        ]

    def build_code_diff(self, pr_number: int) -> str:
        """
        Ghép tất cả file patches thành một chuỗi diff hoàn chỉnh
        (giống định dạng `git diff`).

        Returns:
            str: Toàn bộ code diff của PR, sẵn sàng đưa vào LLM prompt
        """
        files = self.get_pr_files(pr_number)
        lines = []

        # GitHub bỏ trường "patch" với file lớn/binary → lấy nội dung đầy đủ qua Contents API
        head_sha = None
        if any(not (f.get("patch") or "").strip() and f.get("status") != "removed" for f in files):
            try:
                head_sha = self.get_pull_request(pr_number).get("head_sha")
            except Exception:
                head_sha = None

        fetched = 0
        for f in files:
            filename = f["filename"]
            status = f["status"]
            patch = f.get("patch", "")

            lines.append(f"\n--- diff --git a/{filename} b/{filename}")
            lines.append(f"--- Status: {status} | +{f['additions']} -{f['deletions']}")
            if patch:
                lines.append(patch)
            elif status != "removed" and head_sha and fetched < 10:
                fetched += 1
                content = self.get_file_content(filename, head_sha)
                if content:
                    lines.append(f"@@ Nội dung đầy đủ của {filename} @@")
                    lines.append(content[:6000])
                else:
                    lines.append("(Không đọc được nội dung file — kiểm tra quyền Contents: read)")
            else:
                lines.append("(Binary file hoặc không có thay đổi text)")

        diff_text = "\n".join(lines)
        # Giới hạn kích thước để không vượt quá context window của LLM
        max_chars = 12_000
        if len(diff_text) > max_chars:
            diff_text = diff_text[:max_chars] + f"\n\n... (truncated, {len(diff_text)} total chars)"

        return diff_text

    def get_file_content(self, path: str, ref: str = None) -> str:
        """
        Đọc nội dung file qua Contents API (dùng cho file lớn không có patch).

        Returns:
            str: nội dung file, rỗng nếu không đọc được (binary/404).
        """
        try:
            params = {"ref": ref} if ref else None
            url = f"{self.BASE_URL}/repos/{self.repo}/contents/{path}"
            resp = self.session.get(url, params=params, timeout=30,
                                    headers={"Accept": "application/vnd.github.raw+json"})
            if resp.status_code != 200:
                return ""
            return resp.text
        except Exception:
            return ""

    # ==========================================================================
    # PHẦN 3: Post Comment lên PR
    # ==========================================================================

    def post_pr_comment(self, pr_number: int, body: str) -> dict:
        """
        Đăng bình luận (comment) lên Pull Request trên GitHub.

        Args:
            pr_number: Số PR
            body: Nội dung comment (hỗ trợ Markdown)

        Returns:
            dict: Response từ GitHub API (gồm id, html_url của comment)
        """
        url = f"{self.BASE_URL}/repos/{self.repo}/issues/{pr_number}/comments"
        resp = self.session.post(url, json={"body": body}, timeout=30)
        resp.raise_for_status()
        data = resp.json()

        print(f"✅ [GitHub] Đã post comment #{data['id']} lên PR #{pr_number}")
        print(f"   🔗 {data['html_url']}")
        return {
            "comment_id": data["id"],
            "comment_url": data["html_url"],
            "created_at": data.get("created_at", ""),
        }

    def post_review(self, pr_number: int, body: str,
                    event: str = "COMMENT") -> dict:
        """
        Đăng GitHub Review lên PR (khác với comment thông thường).

        Args:
            event: "APPROVE" | "REQUEST_CHANGES" | "COMMENT"
        """
        url = f"{self.BASE_URL}/repos/{self.repo}/pulls/{pr_number}/reviews"
        resp = self.session.post(url, json={"body": body, "event": event}, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        print(f"✅ [GitHub] Đã post Review (event={event}) lên PR #{pr_number}")
        return {"review_id": data.get("id"), "state": data.get("state")}

    # ==========================================================================
    # PHẦN 4: Xác thực Webhook
    # ==========================================================================

    @staticmethod
    def verify_webhook_signature(payload: bytes, signature_header: str,
                                  secret: str) -> bool:
        """
        Xác thực chữ ký HMAC-SHA256 của GitHub Webhook.

        GitHub gửi header: X-Hub-Signature-256: sha256=<hmac>
        Chúng ta tính lại HMAC và so sánh bằng timing-safe compare.

        Returns:
            bool: True nếu hợp lệ, False nếu không hợp lệ / bị giả mạo
        """
        if not signature_header or not signature_header.startswith("sha256="):
            return False

        expected_sig = "sha256=" + hmac.new(
            secret.encode("utf-8"),
            payload,
            hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(expected_sig, signature_header)

    # ==========================================================================
    # PHẦN 5: Kiểm tra kết nối
    # ==========================================================================

    def check_connection(self) -> dict:
        """
        Kiểm tra kết nối GitHub API và quyền truy cập repository.

        Returns:
            dict: { ok, username, repo_accessible, message }
        """
        try:
            # Kiểm tra token hợp lệ
            user_resp = self.session.get(f"{self.BASE_URL}/user", timeout=10)
            user_resp.raise_for_status()
            username = user_resp.json().get("login", "unknown")

            # Kiểm tra quyền truy cập repo
            repo_accessible = False
            repo_message = ""
            if self.repo:
                repo_resp = self.session.get(
                    f"{self.BASE_URL}/repos/{self.repo}", timeout=10
                )
                repo_accessible = repo_resp.status_code == 200
                if not repo_accessible:
                    repo_message = f"Không thể truy cập repo '{self.repo}' (status {repo_resp.status_code})"
                else:
                    repo_message = f"Kết nối repo '{self.repo}' thành công"

            return {
                "ok": True,
                "username": username,
                "repo_accessible": repo_accessible,
                "message": repo_message or f"Đăng nhập thành công: @{username}"
            }

        except requests.exceptions.ConnectionError:
            return {"ok": False, "message": "Không thể kết nối Internet hoặc github.com"}
        except requests.exceptions.HTTPError as e:
            return {"ok": False, "message": f"GitHub API lỗi: {e}"}
        except Exception as e:
            return {"ok": False, "message": f"Lỗi không xác định: {e}"}
