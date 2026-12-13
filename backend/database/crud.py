"""
CRUD Operations — Tuần 9 Extended
════════════════════════════════════════════════════════════════════════════
Thêm đầy đủ CRUD cho:
  - PullRequest (upsert, filter by repo/status)
  - GitComment  (save history of all PR comments)
  - SystemLog   (audit trail toàn bộ hệ thống)
  - DiscussionRound (lưu 5 vòng thảo luận)
  - History APIs: lọc theo repo, PR, trạng thái

Giữ nguyên các operations cũ từ Tuần 5.
"""
import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, desc, and_, or_, text
from datetime import datetime
from typing import List, Optional
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.models import (
    ReviewSession, Issue, TestResult,
    AgentConversation, Report, FAQEntry,
    PullRequest, GitComment, SystemLog, DiscussionRound,
    User, GithubInstallation
)
from core.week9_logger import w9logger


# ══════════════════════════════════════════════════════════════
#  [MỚI - Multi-user] Phân quyền & Cô lập dữ liệu
# ══════════════════════════════════════════════════════════════

async def allowed_repo_names(db: AsyncSession, user: "User") -> Optional[List[str]]:
    """
    Trả về list repo_full_name user được xem, hoặc None nếu admin (xem tất cả).
    User thường: repo cài GitHub App thuộc account của họ (account_login == username).
    """
    if user.role == "security_lead":
        return None
    rows = await db.execute(
        select(GithubInstallation.repo_full_name).where(
            GithubInstallation.account_login == user.username,
            GithubInstallation.is_active == True,
        )
    )
    return [r[0] for r in rows.all()]


def _session_in_allowed(session: "ReviewSession", allowed: Optional[List[str]]) -> bool:
    if allowed is None:
        return True
    name = session.repo_full_name or session.repo_name or ""
    return name in allowed


async def can_view_session(db: AsyncSession, user: "User", session: "ReviewSession") -> bool:
    return _session_in_allowed(session, await allowed_repo_names(db, user))


# ══════════════════════════════════════════════════════════════
#  [MỚI - Multi-user] GithubInstallation
# ══════════════════════════════════════════════════════════════

async def upsert_installation(db: AsyncSession, installation_id: int,
                               account_login: str, repo_full_names: List[str],
                               is_active: bool = True):
    """Đồng bộ 1 installation + danh sách repo (từ webhook installation / installation_repositories)."""
    res = await db.execute(
        select(GithubInstallation).where(GithubInstallation.installation_id == installation_id)
    )
    first = res.scalars().first()
    if first:
        first.account_login = account_login
        first.is_active = is_active

    for repo in repo_full_names:
        res = await db.execute(
            select(GithubInstallation).where(GithubInstallation.repo_full_name == repo)
        )
        row = res.scalar_one_or_none()
        if row:
            row.installation_id = installation_id
            row.account_login = account_login
            row.is_active = is_active
        elif is_active:
            db.add(GithubInstallation(
                installation_id=installation_id,
                account_login=account_login,
                repo_full_name=repo,
                is_active=True,
            ))
    await db.commit()


async def remove_installation_repos(db: AsyncSession, installation_id: int,
                                     repo_full_names: List[str]):
    for repo in repo_full_names:
        await db.execute(
            delete(GithubInstallation).where(
                GithubInstallation.installation_id == installation_id,
                GithubInstallation.repo_full_name == repo,
            )
        )
    await db.commit()


async def list_installations(db: AsyncSession, account_login: str = None) -> List[GithubInstallation]:
    q = select(GithubInstallation).where(GithubInstallation.is_active == True)
    if account_login:
        q = q.where(GithubInstallation.account_login == account_login)
    result = await db.execute(q.order_by(GithubInstallation.created_at.desc()))
    return result.scalars().all()


async def set_installation_active(db: AsyncSession, installation_id: int, is_active: bool):
    await db.execute(
        update(GithubInstallation)
        .where(GithubInstallation.installation_id == installation_id)
        .values(is_active=is_active)
    )
    await db.commit()


async def get_installation_owner(db: AsyncSession, account_login: str) -> Optional["User"]:
    """Tìm user ứng với account/tổ chức GitHub đã cài App."""
    res = await db.execute(
        select(User).where(or_(User.username == account_login,
                               User.github_username == account_login)).limit(1)
    )
    return res.scalar_one_or_none()


async def get_installation_id_for_repo(db: AsyncSession, repo_full_name: str) -> Optional[int]:
    """Lấy installation_id đang active của repo (dùng khi task/webhook thiếu installation_id)."""
    res = await db.execute(
        select(GithubInstallation.installation_id).where(
            GithubInstallation.repo_full_name == repo_full_name,
            GithubInstallation.is_active == True,
        )
    )
    return res.scalar_one_or_none()


# ══════════════════════════════════════════════════════════════
#  [MỚI - Multi-user] Quota lượt quét / tháng
# ══════════════════════════════════════════════════════════════

async def check_and_consume_quota(db: AsyncSession, user: "User") -> bool:
    """Reset theo tháng nếu cần; True nếu còn lượt và tăng monthly_scans_used."""
    now = datetime.utcnow()
    if user.quota_reset_at is None or user.quota_reset_at.month != now.month or user.quota_reset_at.year != now.year:
        user.monthly_scans_used = 0
        user.quota_reset_at = now
    if user.plan == "free" and user.monthly_scans_used >= user.monthly_scan_limit:
        await db.commit()
        return False
    user.monthly_scans_used += 1
    await db.commit()
    return True


# ══════════════════════════════════════════════════════════════
#  [GIỮ NGUYÊN] ReviewSession
# ══════════════════════════════════════════════════════════════

async def create_session(db: AsyncSession, pr_number: int, pr_title: str,
                          pr_url: str = "", repo_name: str = "", author: str = "",
                          repo_full_name: str = None) -> ReviewSession:
    """Tạo phiên review mới."""
    session = ReviewSession(
        pr_number=pr_number, pr_title=pr_title,
        pr_url=pr_url, repo_name=repo_name,
        repo_full_name=repo_full_name or repo_name,
        author=author, status="running"
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    w9logger.db_write("review_sessions", "INSERT", session.id,
                      f"PR #{pr_number} [{repo_name}]")
    return session


async def get_session(db: AsyncSession, session_id: int) -> Optional[ReviewSession]:
    result = await db.execute(select(ReviewSession).where(ReviewSession.id == session_id))
    s = result.scalar_one_or_none()
    w9logger.db_read("review_sessions", f"WHERE id={session_id}", 1 if s else 0)
    return s


async def get_all_sessions(db: AsyncSession, limit: int = 50,
                            repo_name: str = None,
                            status: str = None,
                            repo_names: List[str] = None) -> List[ReviewSession]:
    """Lấy sessions với filter tùy chọn."""
    q = select(ReviewSession).order_by(desc(ReviewSession.created_at))
    if repo_name:
        q = q.where(ReviewSession.repo_name == repo_name)
    if repo_names is not None:
        q = q.where(ReviewSession.repo_name.in_(repo_names))
    if status:
        q = q.where(ReviewSession.status == status)
    q = q.limit(limit)
    result = await db.execute(q)
    rows = result.scalars().all()
    filter_str = f"repo={repo_name or '*'} status={status or '*'}"
    w9logger.db_read("review_sessions", filter_str, len(rows))
    return rows


async def delete_session(db: AsyncSession, session_id: int) -> bool:
    """Xóa session và toàn bộ dữ liệu con. Trả về False nếu không tồn tại."""
    found = await db.execute(select(ReviewSession.id).where(ReviewSession.id == session_id))
    if found.scalar_one_or_none() is None:
        return False
    for model in (GitComment, DiscussionRound, Report, AgentConversation, TestResult, Issue):
        await db.execute(delete(model).where(model.session_id == session_id))
    await db.execute(delete(ReviewSession).where(ReviewSession.id == session_id))
    await db.commit()
    w9logger.db_write("review_sessions", "DELETE", session_id, "cascade children")
    return True


async def update_session_status(db: AsyncSession, session_id: int,
                                 status: str, score: float = None):
    values = {"status": status}
    if status == "completed":
        values["completed_at"] = datetime.utcnow()
    if score is not None:
        values["overall_score"] = score
    await db.execute(update(ReviewSession).where(ReviewSession.id == session_id).values(**values))
    await db.commit()
    w9logger.db_write("review_sessions", "UPDATE", session_id, f"status={status} score={score}")


# ══════════════════════════════════════════════════════════════
#  [GIỮ NGUYÊN] Issues
# ══════════════════════════════════════════════════════════════

async def create_issue(db: AsyncSession, session_id: int, issue_data: dict) -> Issue:
    issue = Issue(session_id=session_id, **issue_data)
    db.add(issue)
    await db.commit()
    await db.refresh(issue)
    return issue


async def create_issues_bulk(db: AsyncSession, session_id: int, issues_data: List[dict]):
    """Bulk insert issues với log."""
    safe_data = []
    for d in issues_data:
        clean = {k: v for k, v in d.items()
                 if k in ["issue_type", "severity", "title", "description",
                           "file_path", "line_number", "code_snippet",
                           "suggestion", "cwe_id", "agreed_severity",
                           "is_false_positive", "confidence",
                           "source_agents", "owasp_category", "discussion_notes"]}
        safe_data.append(clean)

    issues = [Issue(session_id=session_id, **data) for data in safe_data]
    db.add_all(issues)
    await db.commit()
    w9logger.db_write("issues", "BULK INSERT", None,
                      f"{len(issues)} issues cho session {session_id}")


async def get_session_issues(db: AsyncSession, session_id: int,
                              issue_type: str = None,
                              severity: str = None) -> List[Issue]:
    q = select(Issue).where(Issue.session_id == session_id)
    if issue_type:
        q = q.where(Issue.issue_type == issue_type)
    if severity:
        q = q.where(Issue.severity == severity)
    result = await db.execute(q)
    rows = result.scalars().all()
    w9logger.db_read("issues", f"session={session_id} type={issue_type} sev={severity}", len(rows))
    return rows


# ══════════════════════════════════════════════════════════════
#  [GIỮ NGUYÊN] TestResults
# ══════════════════════════════════════════════════════════════

async def create_test_results_bulk(db: AsyncSession, session_id: int, tests_data: List[dict]):
    allowed = ["test_name", "test_code", "language", "status", "output",
               "error_message", "execution_time", "suite_name", "framework", "stack_trace"]
    safe = [{k: v for k, v in d.items() if k in allowed} for d in tests_data]
    tests = [TestResult(session_id=session_id, **data) for data in safe]
    db.add_all(tests)
    await db.commit()
    w9logger.db_write("test_results", "BULK INSERT", None,
                      f"{len(tests)} test results cho session {session_id}")


async def get_session_tests(db: AsyncSession, session_id: int) -> List[TestResult]:
    result = await db.execute(select(TestResult).where(TestResult.session_id == session_id))
    return result.scalars().all()


# ══════════════════════════════════════════════════════════════
#  [GIỮ NGUYÊN] AgentConversation
# ══════════════════════════════════════════════════════════════

async def save_conversation(db: AsyncSession, session_id: int,
                             agent_name: str, role: str,
                             content: str, token_count: int = 0,
                             conversation_type: str = "ai_dialog",
                             round_number: int = None):
    conv = AgentConversation(
        session_id=session_id, agent_name=agent_name,
        role=role, content=content, token_count=token_count,
        conversation_type=conversation_type, round_number=round_number
    )
    db.add(conv)
    await db.commit()
    w9logger.db_write("agent_conversations", "INSERT", None,
                      f"agent={agent_name} type={conversation_type} round={round_number}")


async def save_discussion_rounds_bulk(db: AsyncSession, session_id: int,
                                       rounds: list):
    """Lưu 5 vòng thảo luận từ DiscussionOrchestrator.

    Nhận cả dataclass DiscussionRound lẫn dict (asdict() trong _consensus_to_dict).
    """
    def field(r, name, default):
        return r.get(name, default) if isinstance(r, dict) else getattr(r, name, default)

    for r in rounds:
        participants = field(r, "participants", [])
        dr = DiscussionRound(
            session_id=session_id,
            round_number=field(r, "round_number", 0),
            topic=field(r, "topic", ""),
            participants=participants if isinstance(participants, str) else ",".join(participants),
            arguments_json=json.dumps(field(r, "arguments", {}), ensure_ascii=False),
            verdict=field(r, "verdict", ""),
            reasoning=field(r, "reasoning", ""),
        )
        db.add(dr)

    await db.commit()
    w9logger.db_write("discussion_rounds", "BULK INSERT", None,
                      f"{len(rounds)} rounds cho session {session_id}")


async def get_session_conversations(db: AsyncSession, session_id: int,
                                    agent: str = None,
                                    conv_type: str = None) -> List[AgentConversation]:
    q = (select(AgentConversation)
         .where(AgentConversation.session_id == session_id)
         .order_by(AgentConversation.created_at))
    if agent:
        q = q.where(AgentConversation.agent_name == agent)
    if conv_type:
        q = q.where(AgentConversation.conversation_type == conv_type)
    result = await db.execute(q)
    rows = result.scalars().all()
    w9logger.db_read("agent_conversations",
                     f"session={session_id} agent={agent} type={conv_type}", len(rows))
    return rows


async def get_discussion_rounds(db: AsyncSession, session_id: int) -> List[DiscussionRound]:
    result = await db.execute(
        select(DiscussionRound)
        .where(DiscussionRound.session_id == session_id)
        .order_by(DiscussionRound.round_number)
    )
    return result.scalars().all()


# ══════════════════════════════════════════════════════════════
#  [GIỮ NGUYÊN] Report
# ══════════════════════════════════════════════════════════════

async def create_report(db: AsyncSession, session_id: int, report_data: dict) -> Report:
    allowed = ["summary", "full_report", "total_issues", "critical_count", "high_count",
               "medium_count", "low_count", "tests_passed", "tests_failed",
               "recommendation", "posted_to_github",
               "overall_score_after_discussion", "false_positive_count",
               "sandbox_pass_count", "sandbox_fail_count", "report_file_path"]
    safe = {k: v for k, v in report_data.items() if k in allowed}
    report = Report(session_id=session_id, **safe)
    db.add(report)
    await db.commit()
    await db.refresh(report)
    w9logger.db_write("reports", "INSERT", report.id, f"session {session_id}")
    return report


async def update_report_github_posted(db: AsyncSession, session_id: int,
                                       comment_url: str = None):
    """Đánh dấu báo cáo đã được post lên GitHub."""
    values = {"posted_to_github": True}
    await db.execute(update(Report).where(Report.session_id == session_id).values(**values))
    await db.commit()
    w9logger.db_write("reports", "UPDATE", None,
                      f"posted_to_github=True comment_url={comment_url}")


async def get_session_report(db: AsyncSession, session_id: int) -> Optional[Report]:
    result = await db.execute(select(Report).where(Report.session_id == session_id))
    return result.scalar_one_or_none()


# ══════════════════════════════════════════════════════════════
#  [GIỮ NGUYÊN] FAQ
# ══════════════════════════════════════════════════════════════

async def upsert_faq(db: AsyncSession, category: str, question: str,
                      answer: str, related_cwe: str = None,
                      example_bad: str = None, example_good: str = None):
    result = await db.execute(
        select(FAQEntry).where(FAQEntry.category == category, FAQEntry.question == question)
    )
    existing = result.scalar_one_or_none()
    if existing:
        existing.occurrence_count += 1
        existing.last_seen = datetime.utcnow()
    else:
        db.add(FAQEntry(category=category, question=question, answer=answer,
                        related_cwe=related_cwe, example_bad=example_bad, example_good=example_good))
    await db.commit()


async def get_top_faqs(db: AsyncSession, limit: int = 20) -> List[FAQEntry]:
    result = await db.execute(
        select(FAQEntry).order_by(desc(FAQEntry.occurrence_count)).limit(limit)
    )
    return result.scalars().all()


async def get_faqs_by_category(db: AsyncSession, category: str) -> List[FAQEntry]:
    result = await db.execute(
        select(FAQEntry).where(FAQEntry.category == category)
        .order_by(desc(FAQEntry.occurrence_count))
    )
    return result.scalars().all()


# ══════════════════════════════════════════════════════════════
#  [MỚI - Tuần 9] PullRequest
# ══════════════════════════════════════════════════════════════

async def upsert_pull_request(db: AsyncSession, pr_data: dict) -> PullRequest:
    """
    Thêm mới hoặc cập nhật PullRequest.
    Key: (repo_name, pr_number)
    """
    result = await db.execute(
        select(PullRequest).where(
            PullRequest.repo_name == pr_data.get("repo_name", ""),
            PullRequest.pr_number == pr_data.get("pr_number", 0)
        )
    )
    existing = result.scalar_one_or_none()
    allowed = ["pr_number", "pr_title", "pr_url", "repo_name", "author",
               "base_branch", "head_branch", "pr_status", "pr_body",
               "labels", "reviewers", "additions", "deletions",
               "changed_files", "platform", "platform_pr_id",
               "merged_at", "closed_at"]

    if existing:
        for k, v in pr_data.items():
            if k in allowed and hasattr(existing, k):
                setattr(existing, k, v)
        existing.review_count += 1
        existing.last_reviewed_at = datetime.utcnow()
        existing.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(existing)
        w9logger.db_write("pull_requests", "UPDATE", existing.id,
                          f"PR #{existing.pr_number} [{existing.repo_name}] review_count={existing.review_count}")
        return existing
    else:
        safe = {k: v for k, v in pr_data.items() if k in allowed}
        pr = PullRequest(**safe, review_count=1, last_reviewed_at=datetime.utcnow())
        db.add(pr)
        await db.commit()
        await db.refresh(pr)
        w9logger.db_write("pull_requests", "INSERT", pr.id,
                          f"PR #{pr.pr_number} [{pr.repo_name}]")
        return pr


async def get_pull_requests(db: AsyncSession,
                             repo_name: str = None,
                             pr_status: str = None,
                             author: str = None,
                             limit: int = 50,
                             offset: int = 0,
                             repo_names: List[str] = None) -> tuple[List[PullRequest], int]:
    """Lấy danh sách PRs với filter + pagination. Returns (items, total_count)."""
    q = select(PullRequest)
    count_q = select(func.count(PullRequest.id))

    filters = []
    if repo_name:
        filters.append(PullRequest.repo_name == repo_name)
    if repo_names is not None:
        filters.append(PullRequest.repo_name.in_(repo_names))
    if pr_status:
        filters.append(PullRequest.pr_status == pr_status)
    if author:
        filters.append(PullRequest.author == author)

    if filters:
        q = q.where(and_(*filters))
        count_q = count_q.where(and_(*filters))

    total = (await db.execute(count_q)).scalar()
    q = q.order_by(desc(PullRequest.last_reviewed_at)).limit(limit).offset(offset)
    result = await db.execute(q)
    rows = result.scalars().all()

    w9logger.db_read("pull_requests",
                     f"repo={repo_name or '*'} status={pr_status or '*'} author={author or '*'}",
                     len(rows))
    return rows, total


async def get_pr_by_number(db: AsyncSession, repo_name: str, pr_number: int) -> Optional[PullRequest]:
    result = await db.execute(
        select(PullRequest).where(
            PullRequest.repo_name == repo_name,
            PullRequest.pr_number == pr_number
        )
    )
    return result.scalar_one_or_none()


# ══════════════════════════════════════════════════════════════
#  [MỚI - Tuần 9] GitComment
# ══════════════════════════════════════════════════════════════

async def save_git_comment(db: AsyncSession, session_id: int,
                            comment_result, pr_number: int,
                            repo_name: str) -> GitComment:
    """Lưu kết quả post comment vào database."""
    gc = GitComment(
        session_id=session_id,
        pr_number=pr_number,
        repo_name=repo_name,
        platform=comment_result.platform,
        comment_id=str(comment_result.comment_id) if comment_result.comment_id else None,
        comment_url=comment_result.comment_url,
        is_dry_run=comment_result.is_dry_run,
        success=comment_result.success,
        http_status=comment_result.http_status,
        error_message=comment_result.error_message,
        body_length=comment_result.posted_length,
        original_length=comment_result.original_length,
        truncated=comment_result.truncated,
        elapsed_ms=comment_result.elapsed_ms,
    )
    db.add(gc)
    await db.commit()
    await db.refresh(gc)
    w9logger.db_write("git_comments", "INSERT", gc.id,
                      f"PR #{pr_number} success={gc.success} dry_run={gc.is_dry_run}")
    return gc


async def get_comment_history(db: AsyncSession, session_id: int = None,
                               repo_name: str = None) -> List[GitComment]:
    q = select(GitComment).order_by(desc(GitComment.posted_at))
    if session_id:
        q = q.where(GitComment.session_id == session_id)
    if repo_name:
        q = q.where(GitComment.repo_name == repo_name)
    result = await db.execute(q)
    return result.scalars().all()


# ══════════════════════════════════════════════════════════════
#  [MỚI - Tuần 9] SystemLog
# ══════════════════════════════════════════════════════════════

async def write_system_log(db: AsyncSession,
                            level: str,
                            source: str,
                            event_type: str,
                            message: str,
                            details: dict = None,
                            session_id: int = None,
                            pr_number: int = None,
                            repo_name: str = None,
                            http_method: str = None,
                            http_url: str = None,
                            http_status: int = None,
                            elapsed_ms: float = None):
    """Ghi một dòng log vào bảng system_logs."""
    log_entry = SystemLog(
        level=level,
        source=source,
        event_type=event_type,
        message=message,
        details=json.dumps(details, ensure_ascii=False) if details else None,
        session_id=session_id,
        pr_number=pr_number,
        repo_name=repo_name,
        http_method=http_method,
        http_url=http_url,
        http_status=http_status,
        elapsed_ms=elapsed_ms,
    )
    db.add(log_entry)
    await db.commit()


async def get_system_logs(db: AsyncSession,
                           level: str = None,
                           source: str = None,
                           event_type: str = None,
                           session_id: int = None,
                           repo_name: str = None,
                           limit: int = 100,
                           offset: int = 0) -> tuple[List[SystemLog], int]:
    """Lấy system logs với filter + pagination."""
    q = select(SystemLog)
    count_q = select(func.count(SystemLog.id))

    filters = []
    if level:
        filters.append(SystemLog.level == level.upper())
    if source:
        filters.append(SystemLog.source == source)
    if event_type:
        filters.append(SystemLog.event_type == event_type)
    if session_id:
        filters.append(SystemLog.session_id == session_id)
    if repo_name:
        filters.append(SystemLog.repo_name == repo_name)

    if filters:
        q = q.where(and_(*filters))
        count_q = count_q.where(and_(*filters))

    total = (await db.execute(count_q)).scalar()
    q = q.order_by(desc(SystemLog.created_at)).limit(limit).offset(offset)
    result = await db.execute(q)
    rows = result.scalars().all()

    w9logger.db_read("system_logs",
                     f"level={level or '*'} source={source or '*'} event={event_type or '*'}",
                     len(rows))
    return rows, total


# ══════════════════════════════════════════════════════════════
#  [MỚI - Tuần 9] History API queries
# ══════════════════════════════════════════════════════════════

async def get_pr_history(db: AsyncSession, pr_id: int = None,
                          repo_name: str = None,
                          pr_number: int = None) -> dict:
    """
    Lấy lịch sử đầy đủ của một PR:
    review sessions, issues, conversations, comments, reports.
    """
    # Lấy tất cả sessions của PR này
    q = select(ReviewSession)
    if repo_name and pr_number:
        q = q.where(ReviewSession.repo_name == repo_name,
                    ReviewSession.pr_number == pr_number)
    elif pr_id:
        # Lookup PR trước
        pr_result = await db.execute(select(PullRequest).where(PullRequest.id == pr_id))
        pr = pr_result.scalar_one_or_none()
        if pr:
            q = q.where(ReviewSession.repo_name == pr.repo_name,
                        ReviewSession.pr_number == pr.pr_number)

    q = q.order_by(desc(ReviewSession.created_at))
    sessions_result = await db.execute(q)
    sessions = sessions_result.scalars().all()

    history = []
    for s in sessions:
        issues = await get_session_issues(db, s.id)
        conversations = await get_session_conversations(db, s.id)
        report = await get_session_report(db, s.id)
        comments = await get_comment_history(db, s.id)
        dr = await get_discussion_rounds(db, s.id)

        history.append({
            "session_id": s.id,
            "status": s.status,
            "overall_score": s.overall_score,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            "issues_count": len(issues),
            "conversations_count": len(conversations),
            "discussion_rounds": len(dr),
            "report_exists": report is not None,
            "comment_posted": any(c.success for c in comments),
        })

    return {
        "repo_name": repo_name,
        "pr_number": pr_number,
        "total_reviews": len(sessions),
        "review_history": history,
    }


async def get_statistics(db: AsyncSession, repo_names: List[str] = None) -> dict:
    """Thống kê tổng quan — lọc theo repo user được xem khi repo_names != None."""
    def scoped_sessions(q):
        return q.where(ReviewSession.repo_name.in_(repo_names)) if repo_names is not None else q

    def joined(col, child, fk):
        q = select(col).join(ReviewSession, child.session_id == ReviewSession.id)
        return q.where(ReviewSession.repo_name.in_(repo_names)) if repo_names is not None else q

    total_sessions = (await db.execute(scoped_sessions(select(func.count(ReviewSession.id))))).scalar()
    total_issues = (await db.execute(joined(func.count(Issue.id), Issue, Issue.session_id))).scalar()
    total_tests = (await db.execute(joined(func.count(TestResult.id), TestResult, TestResult.session_id))).scalar()
    passed_tests = (await db.execute(
        joined(func.count(TestResult.id), TestResult, TestResult.session_id).where(TestResult.status == "passed")
    )).scalar()
    avg_score = (await db.execute(
        scoped_sessions(select(func.avg(ReviewSession.overall_score))).where(ReviewSession.status == "completed")
    )).scalar()

    # Week 9 extras
    pr_q = select(func.count(PullRequest.id))
    if repo_names is not None:
        pr_q = pr_q.where(PullRequest.repo_name.in_(repo_names))
    total_prs = (await db.execute(pr_q)).scalar()
    total_comments = (await db.execute(
        joined(func.count(GitComment.id), GitComment, GitComment.session_id)
    )).scalar()
    successful_comments = (await db.execute(
        joined(func.count(GitComment.id), GitComment, GitComment.session_id).where(GitComment.success == True)
    )).scalar()
    log_q = select(func.count(SystemLog.id))
    if repo_names is not None:
        log_q = log_q.where(SystemLog.repo_name.in_(repo_names))
    total_logs = (await db.execute(log_q)).scalar()
    error_logs = (await db.execute(log_q.where(SystemLog.level == "ERROR"))).scalar()

    return {
        "total_sessions":      total_sessions or 0,
        "total_issues":        total_issues or 0,
        "total_tests":         total_tests or 0,
        "passed_tests":        passed_tests or 0,
        "avg_score":           round(avg_score or 0, 1),
        # Week 9
        "total_pull_requests": total_prs or 0,
        "total_git_comments":  total_comments or 0,
        "successful_comments": successful_comments or 0,
        "total_system_logs":   total_logs or 0,
        "error_log_count":     error_logs or 0,
    }
