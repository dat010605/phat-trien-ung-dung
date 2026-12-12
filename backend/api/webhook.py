"""
Webhook Handler - Nhận sự kiện từ GitHub khi có Pull Request mới
Tuần 5: Kết nối GitHub API thật + Chạy Sequential Pipeline (Agent1 → Agent2)
"""
from fastapi import APIRouter, Depends, Request, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
import json
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import settings
from api.auth_routes import get_current_user_dep
from core.github_client import GitHubClient
from core.pipeline import SequentialPipeline, AgentContext
from core.orchestrator import Orchestrator
from core.mock_data import MOCK_PULL_REQUEST, MOCK_CODE_DIFF
from core.async_queue import async_pr_queue
from core.week10_logger import w10logger
from database import crud
from database.database import AsyncSessionLocal

webhook_router = APIRouter()


# ==========================================================================
# PHẦN 1: Background task - chạy Sequential Pipeline
# ==========================================================================

async def _run_week5_pipeline(pr_info: dict, code_diff: str):
    """
    Tuần 5: Chạy Sequential Pipeline (Agent 1 → Agent 2).

    Luồng:
    1. Tạo DB session
    2. Tạo AgentContext từ PR info
    3. Chạy SequentialPipeline (A1 → A2)
    4. Lưu kết quả vào DB
    5. Post comment lên GitHub (nếu không phải Mock Mode)
    """
    print(f"\n🔗 [Webhook] Bắt đầu xử lý PR #{pr_info.get('number')}")

    # --- Tạo DB session ---
    async with AsyncSessionLocal() as db:
        db_session = await crud.create_session(
            db,
            pr_number=pr_info.get("number", 0),
            pr_title=pr_info.get("title", ""),
            pr_url=pr_info.get("url", ""),
            repo_name=pr_info.get("repo", ""),
            author=pr_info.get("author", "unknown"),
        )
        session_id = db_session.id
        print(f"📝 [Webhook] DB Session ID: {session_id}")

    # --- Tạo AgentContext ---
    context = AgentContext(
        pr_number=pr_info.get("number", 0),
        pr_title=pr_info.get("title", ""),
        pr_author=pr_info.get("author", "unknown"),
        pr_url=pr_info.get("url", ""),
        pr_repo=pr_info.get("repo", ""),
        code_diff=code_diff,
        session_id=session_id,
    )

    # --- Chạy Sequential Pipeline ---
    pipeline = SequentialPipeline()
    pipeline_result = await pipeline.run(context)

    reviewer_result = pipeline_result["reviewer"]
    security_result = pipeline_result["security"]
    qa_result = pipeline_result.get("qa", {})

    # --- Lưu kết quả vào DB ---
    async with AsyncSessionLocal() as db:
        all_issues = (
            reviewer_result.get("issues", []) +
            security_result.get("issues", [])
        )
        if all_issues:
            await crud.create_issues_bulk(db, session_id, all_issues)

        # Lưu lịch sử hội thoại
        for msg in reviewer_result.get("conversation", []):
            await crud.save_conversation(db, session_id, "reviewer",
                                         msg["role"], msg["content"])
        for msg in security_result.get("conversation", []):
            await crud.save_conversation(db, session_id, "security",
                                         msg["role"], msg["content"])
        for msg in qa_result.get("conversation", []):
            await crud.save_conversation(db, session_id, "qa",
                                         msg["role"], msg["content"])

        # Lưu test results
        test_results = qa_result.get("test_results", [])
        if test_results:
            await crud.create_test_results_bulk(db, session_id, test_results)

        # Lưu FAQ từ Security Agent
        for faq in security_result.get("faq_entries", []):
            await crud.upsert_faq(
                db,
                category=faq.get("category", "security"),
                question=faq.get("question", ""),
                answer=faq.get("answer", ""),
                related_cwe=faq.get("related_cwe"),
                example_bad=faq.get("example_bad"),
                example_good=faq.get("example_good"),
            )

        # Cập nhật trạng thái session
        await crud.update_session_status(db, session_id, "completed", 0.0)

    # --- Post comment lên GitHub (nếu không phải Mock) ---
    if not settings.MOCK_MODE and settings.GITHUB_TOKEN and pr_info.get("number"):
        try:
            _post_week5_comment(pr_info, reviewer_result, security_result, qa_result)
        except Exception as e:
            print(f"⚠️  [Webhook] Không post được comment lên GitHub: {e}")

    print(f"\n✅ [Webhook] Pipeline hoàn thành cho PR #{pr_info.get('number')}")
    print(f"   Reviewer: {len(reviewer_result.get('issues', []))} lỗi logic")
    print(f"   Security: {len(security_result.get('vulnerabilities', []))} lỗ hổng")
    print(f"   QA: {qa_result.get('tests_passed', 0)} passed, {qa_result.get('tests_failed', 0)} failed")


def _post_week5_comment(pr_info: dict, reviewer: dict, security: dict, qa: dict = None):
    """Tạo comment Markdown và post lên GitHub PR"""
    gh = GitHubClient()
    issues = reviewer.get("issues", [])
    vulns = security.get("vulnerabilities", [])
    qa = qa or {}

    lines = [
        "## 🤖 DevSecOps Multi-Agent Review (Tuần 5)",
        "",
        "### 🔍 Agent 1 - Code Reviewer",
        f"**Score:** {reviewer.get('code_quality_score', 0)}/100",
        f"**Tóm tắt:** {reviewer.get('summary', 'N/A')}",
        f"**Tìm thấy:** {len(issues)} vấn đề logic",
        "",
    ]
    for issue in issues[:3]:
        sev = issue.get("severity", "?").upper()
        lines.append(f"- `[{sev}]` **{issue.get('title', '')}** ({issue.get('file_path', '')})")

    lines += [
        "",
        "### 🛡️ Agent 2 - Security Specialist",
        f"**Score:** {security.get('security_score', 0)}/100 | **Risk:** `{security.get('risk_level', 'N/A').upper()}`",
        f"**Tóm tắt:** {security.get('summary', 'N/A')}",
        f"**Tìm thấy:** {len(vulns)} lỗ hổng bảo mật",
        "",
    ]
    for vuln in vulns[:3]:
        sev = vuln.get("severity", "?").upper()
        cwe = vuln.get("cwe_id", "N/A")
        lines.append(f"- `[{sev}]` **{vuln.get('title', '')}** ({cwe})")

    lines += [
        "",
        "### 🧪 Agent 3 - QA Agent",
        f"**Framework:** `{qa.get('test_framework', 'N/A')}` | **Coverage Est:** `{qa.get('test_coverage_estimate', 0)}%`",
        f"**Kết quả chạy:** ✅ {qa.get('tests_passed', 0)} tests passed | ❌ {qa.get('tests_failed', 0)} tests failed",
        f"**Tóm tắt:** {qa.get('summary', 'N/A')}",
        "",
        "---",
        "*Tự động bởi DevSecOps Multi-Agent System*"
    ]

    gh.post_pr_comment(pr_info["number"], "\n".join(lines))


# ==========================================================================
# PHẦN 2: API Endpoints
# ==========================================================================

@webhook_router.post("/webhook/github",
                     summary="Nhận GitHub webhook events (Tuần 5)")
async def github_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Endpoint nhận webhook từ GitHub khi có Pull Request mới.
    Tuần 5: Lấy diff từ GitHub API thật (khi MOCK_MODE=False)
    """
    payload_bytes = await request.body()
    signature = request.headers.get("X-Hub-Signature-256", "")
    event_type = request.headers.get("X-GitHub-Event", "")

    # --- Xác thực chữ ký HMAC-SHA256 ---
    if not GitHubClient.verify_webhook_signature(
        payload_bytes, signature, settings.GITHUB_WEBHOOK_SECRET
    ):
        raise HTTPException(status_code=403,
                            detail="Invalid webhook signature - request bị từ chối")

    # --- Chỉ xử lý Pull Request events ---
    if event_type != "pull_request":
        return {"message": f"Event '{event_type}' bỏ qua (chỉ xử lý pull_request)"}

    try:
        data = json.loads(payload_bytes)
        action = data.get("action", "")

        if action not in ["opened", "synchronize", "reopened"]:
            return {"message": f"Action '{action}' bỏ qua"}

        pr = data.get("pull_request", {})
        pr_info = {
            "number": pr.get("number"),
            "title": pr.get("title", ""),
            "url": pr.get("html_url", ""),
            "author": pr.get("user", {}).get("login", "unknown"),
            "repo": data.get("repository", {}).get("full_name", ""),
        }

        # --- Lấy code diff ---
        if settings.MOCK_MODE:
            # Dùng mock data khi đang dev
            code_diff = MOCK_CODE_DIFF
            print(f"🧪 [Webhook] MOCK_MODE: dùng mock diff cho PR #{pr_info['number']}")
        else:
            # Lấy diff thật từ GitHub API
            try:
                gh = GitHubClient(repo=pr_info["repo"])
                code_diff = gh.build_code_diff(pr_info["number"])
            except Exception as e:  # không review bằng dữ liệu giả; GitHub sẽ cho redeliver
                raise HTTPException(status_code=502, detail=f"Không lấy được diff từ GitHub: {e}")

        # --- Tối ưu hóa Tuần 10: Enqueue vào Async Queue (< 20ms response) ---
        enqueue_res = await async_pr_queue.enqueue(pr_info, code_diff)
        w10logger.success(f"[Webhook] Đã tiếp nhận PR #{pr_info['number']} vào Async Queue | Task: {enqueue_res['task_id']}")

        return {
            "message": "✅ Pull Request đã được tiếp nhận vào Hàng đợi Bất đồng bộ (Async Queue)",
            "task_id": enqueue_res["task_id"],
            "queue_position": enqueue_res["queue_position"],
            "estimated_wait_seconds": enqueue_res["estimated_wait_seconds"],
            "pr_number": pr_info["number"],
            "pr_title": pr_info["title"],
            "mode": "mock" if settings.MOCK_MODE else "production",
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@webhook_router.post("/review/mock",
                     summary="Test: Chạy pipeline với Mock PR qua Async Queue")
@webhook_router.post("/api/review/mock-pr",
                     summary="Test: Chạy pipeline với Mock PR qua Async Queue (Alias)")
async def run_mock_review(_user=Depends(get_current_user_dep)):
    """
    Endpoint test: Đẩy Mock PR vào Hàng đợi Bất đồng bộ (Async Queue).
    Dùng để demo kết quả mượt mà, phản hồi ngay lập tức.
    """
    enqueue_res = await async_pr_queue.enqueue(
        MOCK_PULL_REQUEST,
        MOCK_CODE_DIFF
    )
    return {
        "message": "🚀 Mock Pull Request đã được tiếp nhận vào Async Queue!",
        "task_id": enqueue_res["task_id"],
        "queue_position": enqueue_res["queue_position"],
        "pr_number": MOCK_PULL_REQUEST["number"],
        "pr_title": MOCK_PULL_REQUEST["title"],
        "pipeline": "Agent 1 (Reviewer) → Agent 2 (Security) → Agent 3 (QA) → Discussion",
        "note": "Theo dõi tiến độ tại GET /api/queue/task/" + enqueue_res["task_id"],
    }


@webhook_router.get("/webhook/test-connection",
                    summary="Kiểm tra kết nối GitHub API")
async def test_github_connection(_user=Depends(get_current_user_dep)):
    """
    Kiểm tra GitHub Token và kết nối API có hoạt động không.
    """
    if not settings.GITHUB_TOKEN or settings.GITHUB_TOKEN == "your_github_token_here":
        return {
            "connected": False,
            "message": "GITHUB_TOKEN chưa được cấu hình trong file .env",
            "mock_mode": settings.MOCK_MODE,
        }

    gh = GitHubClient()
    result = gh.check_connection()
    return {
        "connected": result["ok"],
        "message": result["message"],
        "mock_mode": settings.MOCK_MODE,
        "github_repo": settings.GITHUB_REPO or "(chưa cấu hình)",
    }
