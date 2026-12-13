"""
History API Routes — Tuần 9
════════════════════════════════════════════════════════════════════════════
RESTful endpoints tra cứu lịch sử kiểm tra mã nguồn:

  GET  /api/history/prs                         → Danh sách Pull Requests
  GET  /api/history/prs/{repo}/{pr_number}       → Chi tiết một PR
  GET  /api/history/pr/{session_id}/conversations→ Lịch sử hội thoại Agent
  GET  /api/history/pr/{session_id}/issues       → Issues được phát hiện
  GET  /api/history/pr/{session_id}/discussion   → 5 vòng thảo luận chéo
  GET  /api/history/pr/{session_id}/report       → Final Report Markdown
  GET  /api/history/pr/{session_id}/git-comments → Lịch sử comment GitHub
  GET  /api/logs                                 → System logs với filter
  GET  /api/logs/stats                           → Thống kê logs
  POST /api/history/pr/{session_id}/post-comment → Post report lên GitHub

Tất cả endpoints hỗ trợ filter + pagination.
"""
import os
import sys
import json
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.database import get_db
from database import crud
from database.models import User
from api.auth_routes import get_current_user_dep
from core.week9_logger import w9logger

history_router = APIRouter(prefix="/api/history", tags=["History — Tuần 9"])
logs_router    = APIRouter(prefix="/api/logs",    tags=["SystemLogs — Tuần 9"])
git_router     = APIRouter(prefix="/api/git",     tags=["GitComment — Tuần 9"])


def _deny_unless_allowed(allowed, repo: str):
    if allowed is not None and repo not in allowed:
        raise HTTPException(status_code=403, detail="Bạn không có quyền truy cập repository này.")


async def _get_session_or_deny(db: AsyncSession, user: User, session_id: int):
    session = await crud.get_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session không tồn tại")
    if not await crud.can_view_session(db, user, session):
        raise HTTPException(status_code=403, detail="Bạn không có quyền truy cập PR này.")
    return session


def _severity_counts(issues) -> dict:
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for i in issues:
        sev = (i.agreed_severity or i.severity or "medium").lower()
        if sev in counts:
            counts[sev] += 1
    return counts


def _fallback_report_markdown(session, issues, tests) -> str:
    """Dựng báo cáo từ dữ liệu DB cho các session cũ chưa lưu bảng reports."""
    counts = _severity_counts(issues)
    passed = sum(1 for t in tests if (t.status or "").lower() == "passed")
    failed = sum(1 for t in tests if (t.status or "").lower() == "failed")

    lines = [
        f"# 🤖 Báo cáo DevSecOps — PR #{session.pr_number}",
        "",
        f"**{session.pr_title}**",
        "",
        f"- Repository: `{session.repo_name or 'N/A'}`",
        f"- Trạng thái: `{session.status}` | Điểm: {session.overall_score or 0}/100",
        f"- Tổng vấn đề: **{len(issues)}** "
        f"(critical {counts['critical']}, high {counts['high']}, "
        f"medium {counts['medium']}, low {counts['low']})",
        f"- Unit tests: ✅ {passed} passed | ❌ {failed} failed",
        "",
        "## Chi tiết vấn đề",
        "",
    ]
    if not issues:
        lines.append("Không phát hiện vấn đề nào.")
    for i in issues[:30]:
        sev = (i.agreed_severity or i.severity or "unknown").upper()
        lines.append(f"- **[{sev}] {i.title}** — `{i.file_path or 'N/A'}`")
        if i.description:
            lines.append(f"  {i.description}")
        if i.suggestion:
            lines.append(f"  _Gợi ý:_ {i.suggestion}")
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────
#  Pydantic Models (Request bodies)
# ─────────────────────────────────────────────────────────────
class PostCommentRequest(BaseModel):
    session_id:    int
    repo_name:     str
    pr_number:     int
    platform:      str = "github"    # "github" | "gitlab" | "mock"
    token:         Optional[str] = None  # None → dry-run
    dry_run:       bool = True
    delete_old:    bool = False


# ════════════════════════════════════════════════════════════
#  HISTORY — Pull Requests
# ════════════════════════════════════════════════════════════

@history_router.get(
    "/prs",
    summary="[W9] Danh sách Pull Requests đã review",
    description=(
        "Lấy danh sách PRs với bộ lọc tùy chọn. "
        "Hỗ trợ filter theo repository, trạng thái PR, tác giả. "
        "Kết quả được phân trang."
    )
)
async def list_pull_requests(
    repo:    Optional[str] = Query(None,  description="Filter theo repository (vd: example/myapp)"),
    status:  Optional[str] = Query(None,  description="Trạng thái PR: open|closed|merged|draft"),
    author:  Optional[str] = Query(None,  description="Filter theo tác giả PR"),
    limit:   int            = Query(20,   ge=1, le=100, description="Số bản ghi trả về"),
    offset:  int            = Query(0,    ge=0,         description="Vị trí bắt đầu (pagination)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    w9logger.info(f"GET /api/history/prs | repo={repo} status={status} author={author} limit={limit}")

    allowed = await crud.allowed_repo_names(db, current_user)
    if repo:
        _deny_unless_allowed(allowed, repo)

    prs, total = await crud.get_pull_requests(
        db, repo_name=repo, pr_status=status, author=author,
        limit=limit, offset=offset, repo_names=allowed
    )

    # Nếu chưa có data trong bảng pull_requests → fallback về review_sessions
    if total == 0:
        sessions = await crud.get_all_sessions(db, limit=limit, repo_name=repo, status=status,
                                               repo_names=allowed)
        w9logger.info(f"  Fallback sang review_sessions: {len(sessions)} records")
        return {
            "total": len(sessions),
            "limit": limit,
            "offset": offset,
            "source": "review_sessions (fallback)",
            "items": [
                {
                    "id": s.id,
                    "pr_number": s.pr_number,
                    "pr_title": s.pr_title,
                    "pr_url": s.pr_url,
                    "repo_name": s.repo_name,
                    "author": s.author,
                    "status": s.status,
                    "overall_score": s.overall_score,
                    "created_at": s.created_at.isoformat() if s.created_at else None,
                    "review_count": 1,
                }
                for s in sessions
            ]
        }

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "source": "pull_requests",
        "items": [
            {
                "id": pr.id,
                "pr_number": pr.pr_number,
                "pr_title": pr.pr_title,
                "pr_url": pr.pr_url,
                "repo_name": pr.repo_name,
                "author": pr.author,
                "base_branch": pr.base_branch,
                "head_branch": pr.head_branch,
                "pr_status": pr.pr_status,
                "platform": pr.platform,
                "additions": pr.additions,
                "deletions": pr.deletions,
                "changed_files": pr.changed_files,
                "review_count": pr.review_count,
                "last_reviewed_at": pr.last_reviewed_at.isoformat() if pr.last_reviewed_at else None,
                "created_at": pr.created_at.isoformat() if pr.created_at else None,
            }
            for pr in prs
        ]
    }


@history_router.get(
    "/prs/{repo_owner}/{repo_name}/{pr_number}",
    summary="[W9] Lịch sử đầy đủ của một Pull Request"
)
async def get_pr_full_history(
    repo_owner: str,
    repo_name:  str,
    pr_number:  int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """Xem lịch sử tất cả lần review của một PR cụ thể."""
    full_repo = f"{repo_owner}/{repo_name}"
    w9logger.info(f"GET /api/history/prs/{full_repo}/{pr_number}")

    _deny_unless_allowed(await crud.allowed_repo_names(db, current_user), full_repo)
    history = await crud.get_pr_history(db, repo_name=full_repo, pr_number=pr_number)
    if not history["review_history"]:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy lịch sử cho PR #{pr_number} trong {full_repo}")

    return history


# ════════════════════════════════════════════════════════════
#  HISTORY — Session-level detail
# ════════════════════════════════════════════════════════════

@history_router.delete(
    "/issues/{issue_id}",
    summary="[W9] Xóa một Pull Request khỏi danh sách theo dõi"
)
async def delete_history_issue(
    issue_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """Xóa session review (dòng PR trên Dashboard) và toàn bộ issues/báo cáo liên quan."""
    w9logger.info(f"DELETE /api/history/issues/{issue_id}")

    session = await crud.get_session(db, issue_id)
    if not session:
        raise HTTPException(status_code=404, detail="Không tìm thấy PR/Issue cần xóa")
    if not await crud.can_view_session(db, current_user, session):
        raise HTTPException(status_code=403, detail="Bạn không có quyền xóa PR của người khác.")
    if not await crud.delete_session(db, issue_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy PR/Issue cần xóa")

    return {"status": "deleted", "id": issue_id}


@history_router.get(
    "/pr/{session_id}/conversations",
    summary="[W9] Lịch sử hội thoại đầy đủ của 3 Agent",
    description=(
        "Xem toàn bộ lịch sử prompt + response + discussion rounds của phiên review. "
        "Hỗ trợ filter theo agent name và conversation type."
    )
)
async def get_pr_conversations(
    session_id:   int,
    agent:        Optional[str] = Query(None, description="reviewer|security|qa|orchestrator"),
    conv_type:    Optional[str] = Query(None, description="ai_dialog|discussion_intro|cross_validation|sandbox_integration|fp_elimination|severity_consensus"),
    include_full: bool          = Query(False, description="True = trả về content đầy đủ (không cắt)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    w9logger.info(f"GET /api/history/pr/{session_id}/conversations | agent={agent} type={conv_type}")

    session = await _get_session_or_deny(db, current_user, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session không tồn tại")

    convs = await crud.get_session_conversations(db, session_id, agent=agent, conv_type=conv_type)
    dr    = await crud.get_discussion_rounds(db, session_id)

    max_len = None if include_full else 500

    def truncate(text: str) -> str:
        if max_len and len(text) > max_len:
            return text[:max_len] + f"... [{len(text) - max_len} ký tự còn lại]"
        return text

    return {
        "session_id":    session_id,
        "pr_number":     session.pr_number,
        "pr_title":      session.pr_title,
        "repo_name":     session.repo_name,
        "filter_agent":  agent,
        "filter_type":   conv_type,
        "total_messages": len(convs),
        "discussion_rounds_saved": len(dr),
        "conversations": [
            {
                "id":                c.id,
                "agent_name":        c.agent_name,
                "role":              c.role,
                "conversation_type": c.conversation_type,
                "round_number":      c.round_number,
                "content":           truncate(c.content),
                "content_length":    len(c.content),
                "token_count":       c.token_count,
                "created_at":        c.created_at.isoformat() if c.created_at else None,
            }
            for c in convs
        ],
        "discussion_rounds": [
            {
                "round_number": r.round_number,
                "topic":        r.topic,
                "participants": r.participants,
                "verdict":      r.verdict,
                "reasoning":    r.reasoning,
                "fp_removed":   r.fp_removed,
                "created_at":   r.created_at.isoformat() if r.created_at else None,
            }
            for r in dr
        ]
    }


@history_router.get(
    "/pr/{session_id}/issues",
    summary="[W9] Danh sách issues sau thảo luận chéo"
)
async def get_pr_issues(
    session_id: int,
    issue_type: Optional[str] = Query(None, description="logic|security|test_failure"),
    severity:   Optional[str] = Query(None, description="critical|high|medium|low|info"),
    fp_only:    bool          = Query(False, description="Chỉ hiển thị False Positives đã loại bỏ"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    w9logger.info(f"GET /api/history/pr/{session_id}/issues | type={issue_type} sev={severity}")

    session = await _get_session_or_deny(db, current_user, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session không tồn tại")

    issues = await crud.get_session_issues(db, session_id, issue_type=issue_type, severity=severity)
    if fp_only:
        issues = [i for i in issues if i.is_false_positive]

    # Stats
    confirmed = [i for i in issues if not i.is_false_positive]
    fp_list   = [i for i in issues if i.is_false_positive]
    sev_dist  = {}
    for i in confirmed:
        s = i.agreed_severity or i.severity
        sev_dist[s] = sev_dist.get(s, 0) + 1

    return {
        "session_id": session_id,
        "pr_title":   session.pr_title,
        "repo_name":  session.repo_name,
        "summary": {
            "total_issues":       len(issues),
            "confirmed_issues":   len(confirmed),
            "false_positives":    len(fp_list),
            "severity_distribution": sev_dist,
        },
        "issues": [
            {
                "id":               i.id,
                "issue_type":       i.issue_type,
                "severity":         i.severity,
                "agreed_severity":  i.agreed_severity or i.severity,
                "title":            i.title,
                "description":      i.description,
                "file_path":        i.file_path,
                "line_number":      i.line_number,
                "suggestion":       i.suggestion,
                "cwe_id":           i.cwe_id,
                "owasp_category":   i.owasp_category,
                "confidence":       i.confidence,
                "source_agents":    i.source_agents,
                "is_false_positive": i.is_false_positive,
                "created_at":       i.created_at.isoformat() if i.created_at else None,
            }
            for i in issues
        ]
    }


@history_router.get(
    "/pr/{session_id}/discussion",
    summary="[W9] Xem 5 vòng thảo luận chéo"
)
async def get_discussion_log(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """Xem lại toàn bộ quá trình thảo luận chéo 5 vòng."""
    w9logger.info(f"GET /api/history/pr/{session_id}/discussion")

    session = await _get_session_or_deny(db, current_user, session_id)

    dr = await crud.get_discussion_rounds(db, session_id)

    rounds = []
    for r in dr:
        args = {}
        if r.arguments_json:
            try:
                args = json.loads(r.arguments_json)
            except Exception:
                pass
        rounds.append({
            "round_number": r.round_number,
            "topic":        r.topic,
            "participants": r.participants.split(",") if r.participants else [],
            "arguments":    args,
            "verdict":      r.verdict,
            "reasoning":    r.reasoning,
            "issues_before": r.issues_before,
            "issues_after":  r.issues_after,
            "fp_removed":    r.fp_removed,
            "created_at":   r.created_at.isoformat() if r.created_at else None,
        })

    return {
        "session_id":   session_id,
        "pr_title":     session.pr_title,
        "total_rounds": len(rounds),
        "rounds":       rounds,
    }


@history_router.get(
    "/pr/{session_id}/report",
    summary="[W9] Xem Final Report Markdown"
)
async def get_session_report(
    session_id:  int,
    format:      str = Query("json", description="json | markdown"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """Xem báo cáo tổng hợp. format=markdown trả về raw Markdown text."""
    w9logger.info(f"GET /api/history/pr/{session_id}/report | format={format}")

    session = await _get_session_or_deny(db, current_user, session_id)

    report = await crud.get_session_report(db, session_id)
    if not report:
        # Session cũ/pipeline lỗi lưu report: dựng báo cáo từ issues + tests đã lưu
        issues = await crud.get_session_issues(db, session_id)
        tests = await crud.get_session_tests(db, session_id)
        counts = _severity_counts(issues)
        fallback_md = _fallback_report_markdown(session, issues, tests)
        if format == "markdown":
            return PlainTextResponse(content=fallback_md, media_type="text/markdown")
        return {
            "session_id":       session_id,
            "pr_number":        session.pr_number,
            "pr_title":         session.pr_title,
            "summary":          f"Báo cáo dựng từ dữ liệu đã lưu cho PR #{session.pr_number}.",
            "recommendation":   "",
            "overall_score":    session.overall_score,
            "score_after_discussion": None,
            "total_issues":     len(issues),
            "critical_count":   counts["critical"],
            "high_count":       counts["high"],
            "medium_count":     counts["medium"],
            "low_count":        counts["low"],
            "tests_passed":     sum(1 for t in tests if (t.status or "").lower() == "passed"),
            "tests_failed":     sum(1 for t in tests if (t.status or "").lower() == "failed"),
            "false_positive_count": sum(1 for i in issues if i.is_false_positive),
            "sandbox_pass":     0,
            "sandbox_fail":     0,
            "posted_to_github": False,
            "report_file_path": None,
            "full_report_length": len(fallback_md),
            "created_at":       None,
            "fallback":         True,
        }

    if format == "markdown":
        return PlainTextResponse(
            content=report.full_report or "",
            media_type="text/markdown",
        )

    return {
        "session_id":       session_id,
        "pr_number":        session.pr_number,
        "pr_title":         session.pr_title,
        "summary":          report.summary,
        "recommendation":   report.recommendation,
        "overall_score":    session.overall_score,
        "score_after_discussion": report.overall_score_after_discussion,
        "total_issues":     report.total_issues,
        "critical_count":   report.critical_count,
        "high_count":       report.high_count,
        "medium_count":     report.medium_count,
        "low_count":        report.low_count,
        "tests_passed":     report.tests_passed,
        "tests_failed":     report.tests_failed,
        "false_positive_count": report.false_positive_count,
        "sandbox_pass":     report.sandbox_pass_count,
        "sandbox_fail":     report.sandbox_fail_count,
        "posted_to_github": report.posted_to_github,
        "report_file_path": report.report_file_path,
        "full_report_length": len(report.full_report or ""),
        "created_at":       report.created_at.isoformat() if report.created_at else None,
    }


@history_router.get(
    "/pr/{session_id}/git-comments",
    summary="[W9] Lịch sử comment đã post lên GitHub/GitLab"
)
async def get_git_comment_history(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    w9logger.info(f"GET /api/history/pr/{session_id}/git-comments")

    await _get_session_or_deny(db, current_user, session_id)
    comments = await crud.get_comment_history(db, session_id=session_id)
    return {
        "session_id": session_id,
        "total":      len(comments),
        "comments": [
            {
                "id":            c.id,
                "platform":      c.platform,
                "pr_number":     c.pr_number,
                "repo_name":     c.repo_name,
                "comment_id":    c.comment_id,
                "comment_url":   c.comment_url,
                "is_dry_run":    c.is_dry_run,
                "success":       c.success,
                "http_status":   c.http_status,
                "error_message": c.error_message,
                "body_length":   c.body_length,
                "truncated":     c.truncated,
                "elapsed_ms":    c.elapsed_ms,
                "posted_at":     c.posted_at.isoformat() if c.posted_at else None,
            }
            for c in comments
        ]
    }


# ════════════════════════════════════════════════════════════
#  SYSTEM LOGS
# ════════════════════════════════════════════════════════════

@logs_router.get(
    "",
    summary="[W9] Xem System Logs",
    description=(
        "Xem audit trail hệ thống. Hỗ trợ filter theo level, source, event_type, "
        "session, repository. Kết quả được phân trang."
    )
)
async def get_system_logs(
    level:      Optional[str] = Query(None,  description="DEBUG|INFO|WARNING|ERROR|CRITICAL"),
    source:     Optional[str] = Query(None,  description="Module nguồn (vd: git_comment_service)"),
    event_type: Optional[str] = Query(None,  description="Loại sự kiện (vd: git_api_request)"),
    session_id: Optional[int] = Query(None,  description="Filter theo session ID"),
    repo_name:  Optional[str] = Query(None,  description="Filter theo repository"),
    limit:      int           = Query(50,    ge=1, le=500),
    offset:     int           = Query(0,     ge=0),
    db: AsyncSession = Depends(get_db),
):
    w9logger.info(f"GET /api/logs | level={level} source={source} limit={limit}")

    logs, total = await crud.get_system_logs(
        db, level=level, source=source, event_type=event_type,
        session_id=session_id, repo_name=repo_name,
        limit=limit, offset=offset
    )

    return {
        "total":  total,
        "limit":  limit,
        "offset": offset,
        "items": [
            {
                "id":          lg.id,
                "level":       lg.level,
                "source":      lg.source,
                "event_type":  lg.event_type,
                "message":     lg.message,
                "session_id":  lg.session_id,
                "pr_number":   lg.pr_number,
                "repo_name":   lg.repo_name,
                "http_method": lg.http_method,
                "http_url":    lg.http_url,
                "http_status": lg.http_status,
                "elapsed_ms":  lg.elapsed_ms,
                "created_at":  lg.created_at.isoformat() if lg.created_at else None,
            }
            for lg in logs
        ]
    }


@logs_router.get("/stats", summary="[W9] Thống kê tổng quan logs + hệ thống")
async def get_log_stats(db: AsyncSession = Depends(get_db)):
    w9logger.info("GET /api/logs/stats")
    stats = await crud.get_statistics(db)
    return {
        "system_overview": stats,
        "log_file_path": w9logger.get_log_file_path(),
    }


# ════════════════════════════════════════════════════════════
#  GIT COMMENT — Post report to PR
# ════════════════════════════════════════════════════════════

@git_router.post(
    "/post-comment",
    summary="[W9] Post Final Report lên GitHub/GitLab PR comment"
)
async def post_report_comment(
    request: PostCommentRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Đẩy Final Report Markdown lên comment của Pull Request.

    - Nếu `dry_run=true` hoặc `token` không được cung cấp → chạy mock mode
    - Tự động lưu kết quả vào bảng git_comments
    - Ghi log toàn bộ request/response
    """
    from core.git_comment_service import GitCommentService

    w9logger.section(f"POST COMMENT → PR #{request.pr_number} [{request.repo_name}]")
    w9logger.info(
        f"  platform={request.platform} dry_run={request.dry_run} "
        f"token={'SET' if request.token else 'NOT SET'}"
    )

    # Lấy report từ database
    report = await crud.get_session_report(db, request.session_id)
    if not report:
        raise HTTPException(
            status_code=404,
            detail=f"Không tìm thấy báo cáo cho session {request.session_id}"
        )

    session = await crud.get_session(db, request.session_id)

    # Log to system_logs
    await crud.write_system_log(
        db, level="INFO", source="git_router",
        event_type="git_post_comment_start",
        message=f"Bắt đầu post comment PR #{request.pr_number}",
        details={"dry_run": request.dry_run, "platform": request.platform},
        session_id=request.session_id,
        pr_number=request.pr_number,
        repo_name=request.repo_name,
    )

    # Khởi tạo service
    service = GitCommentService(
        platform=request.platform,
        token=request.token,
        repo=request.repo_name,
        dry_run=request.dry_run or not request.token,
    )

    # Xóa comment cũ nếu được yêu cầu
    if request.delete_old and not request.dry_run:
        deleted = await service.delete_bot_comments(request.pr_number)
        w9logger.info(f"  Đã xóa {deleted} comment cũ")

    # Post comment
    pr_title = session.pr_title if session else f"PR #{request.pr_number}"
    result = await service.post_report(
        pr_number=request.pr_number,
        report_markdown=report.full_report or "",
        pr_title=pr_title,
    )

    # Lưu vào database
    await crud.save_git_comment(
        db, request.session_id, result,
        request.pr_number, request.repo_name
    )

    # Cập nhật report nếu thành công
    if result.success:
        await crud.update_report_github_posted(db, request.session_id, result.comment_url)

    # Log kết quả
    await crud.write_system_log(
        db, level="INFO" if result.success else "ERROR",
        source="git_router",
        event_type="git_post_comment_done",
        message=f"Post comment {'OK' if result.success else 'FAILED'} | HTTP {result.http_status}",
        details={
            "success": result.success,
            "comment_url": result.comment_url,
            "elapsed_ms": result.elapsed_ms,
            "dry_run": result.is_dry_run,
        },
        session_id=request.session_id,
        pr_number=request.pr_number,
        repo_name=request.repo_name,
        http_method="POST",
        http_status=result.http_status,
        elapsed_ms=result.elapsed_ms,
    )

    status_text = "✅ Thành công" if result.success else "❌ Thất bại"
    return {
        "status":         "success" if result.success else "error",
        "message":        f"{status_text} {'[DRY-RUN]' if result.is_dry_run else '[LIVE]'}",
        "platform":       result.platform,
        "comment_id":     result.comment_id,
        "comment_url":    result.comment_url,
        "http_status":    result.http_status,
        "is_dry_run":     result.is_dry_run,
        "truncated":      result.truncated,
        "original_length": result.original_length,
        "posted_length":  result.posted_length,
        "elapsed_ms":     result.elapsed_ms,
        "error_message":  result.error_message,
    }


@git_router.get(
    "/check-connection",
    summary="[W9] Kiểm tra kết nối GitHub/GitLab API"
)
async def check_git_connection(
    platform: str           = Query("github"),
    token:    Optional[str] = Query(None),
    repo:     str           = Query(""),
):
    """Kiểm tra token và kết nối API. Dùng để verify setup trước khi post."""
    from core.git_comment_service import GitCommentService
    w9logger.info(f"GET /api/git/check-connection | platform={platform} token={'SET' if token else 'NOT SET'}")

    service = GitCommentService(platform=platform, token=token, repo=repo, dry_run=not token)
    result = await service.check_connection()
    return result
