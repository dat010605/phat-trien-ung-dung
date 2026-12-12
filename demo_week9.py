# -*- coding: utf-8 -*-
"""
demo_week9.py — Script giả lập Tuần 9: Git Comment + DB History + System Logs
================================================================================
Chay hoan toan OFFLINE — khong can GitHub Token that hay server FastAPI.

Quy trinh:
  1. Khoi tao DB (SQLite) va tao ban ghi mau
  2. Gia lap post comment len GitHub PR (dry-run mode)
  3. Luu lich su vao cac bang: PullRequests, GitComments, SystemLogs, DiscussionRounds
  4. Tra cuu va in lai lich su (History API simulation)
  5. In System Logs tu file

Cach chay:
    python -X utf8 demo_week9.py
"""
import asyncio
import sys
import os
import json
import io
import time

# Fix UTF-8 on Windows
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    os.environ["PYTHONUTF8"] = "1"

# Paths
ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(ROOT, "backend")
sys.path.insert(0, BACKEND)
sys.path.insert(0, ROOT)

# ── Imports ──
from core.week9_logger import w9logger, C
from core.git_comment_service import GitCommentService


# ══════════════════════════════════════════════════════════════
#  MOCK DATA
# ══════════════════════════════════════════════════════════════
MOCK_PR_INFO = {
    "pr_number":   42,
    "pr_title":    "feat: Them he thong xac thuc nguoi dung",
    "pr_url":      "https://github.com/example/myapp/pull/42",
    "repo_name":   "example/myapp",
    "author":      "developer_nguyen",
    "base_branch": "main",
    "head_branch": "feature/user-auth",
    "platform":    "github",
    "pr_status":   "open",
    "additions":   155,
    "deletions":   12,
    "changed_files": 3,
}

MOCK_REPORT_MARKDOWN = """# DevSecOps Multi-Agent Report — Tuan 8+9

> **Pull Request #42**: feat: Them he thong xac thuc nguoi dung
> **Author**: `developer_nguyen` | **Repository**: `example/myapp`
> **Overall Risk**: CRITICAL | **Score**: 15/100

---

## Ket qua Tong hop

| Chi so | Gia tri |
|--------|---------|
| Issues xac nhan | **12** (4 Critical, 3 High, 4 Medium, 1 Low) |
| False Positives loai bo | **0** (0.0%) |
| Sandbox Tests | 18 passed / 1 failed |
| Overall Score | **15/100** |

## Recommendation: REQUEST CHANGES

---

## Agent 1: Code Reviewer (Score: 35/100)
- Loi chia cho 0 trong ham divide()
- Hardcoded secret key
- Khong validate input am

## Agent 2: Security Specialist (Score: 20/100)
- SQL Injection trong login_user() [CWE-89]
- XSS trong profile.html [CWE-79]
- Mat khau luu dang plaintext [CWE-256]
- CSRF vulnerability [CWE-352]

## Agent 3: QA Agent (Coverage: 72%)
- 3 test suites, 27 test cases
- 18 passed, 1 failed (test discount am)

---
*Bao cao tu dong boi DevSecOps Multi-Agent System — Tuan 9*
"""

MOCK_SESSION_DATA = {
    "session_id": 1001,
    "overall_score": 15.0,
    "status": "completed",
}

MOCK_DISCUSSION_ROUNDS = [
    {
        "round_number": 1, "topic": "Introduction & Initial Findings",
        "participants": ["reviewer", "security", "qa"],
        "arguments": {
            "reviewer": "Toi phat hien 6 issues code quality.",
            "security": "Toi phat hien 5 lo hong bao mat nghiem trong.",
            "qa":       "18/19 tests passed trong sandbox.",
        },
        "verdict": "Moi agent da trinh bay findings.",
        "reasoning": "Tong hop bao cao dau vao tu 3 agent.",
    },
    {
        "round_number": 2, "topic": "Cross-Agent Validation",
        "participants": ["reviewer", "security", "qa"],
        "arguments": {
            "reviewer": "Xac nhan SQL Injection va XSS co backing tu code quality analysis.",
            "security": "Issues logic dan den lo hong bao mat.",
            "qa":       "Test failures xac nhan loi logic thuc te.",
        },
        "verdict": "Cross-validation hoan tat. 0/12 issues da-agent.",
        "reasoning": "Doi chieu findings giua 3 agent.",
    },
    {
        "round_number": 3, "topic": "Sandbox Execution Integration",
        "participants": ["reviewer", "security", "qa"],
        "arguments": {
            "reviewer": "Sandbox xac nhan cac issues logic.",
            "security": "Test failures cho thay code path co the bi khai thac.",
            "qa":       "1 test suite failed: TestCalculator (discount am).",
        },
        "verdict": "Sandbox chay 3 suites: 18 passed, 1 failed.",
        "reasoning": "Ket hop runtime evidence vao issues.",
    },
    {
        "round_number": 4, "topic": "False Positive Elimination",
        "participants": ["reviewer", "security", "qa"],
        "arguments": {
            "reviewer": "Dong y loai 0 FP — tat ca issues deu co evidence.",
            "security": "Moi security issue deu duoc giu lai.",
            "qa":       "Test failures khong contradict confirmed issues.",
        },
        "verdict": "Loai bo 0 false positives. Con lai 12 issues.",
        "reasoning": "Ap dung 3 quy tac loc FP.",
    },
    {
        "round_number": 5, "topic": "Severity Consensus",
        "participants": ["reviewer", "security", "qa"],
        "arguments": {
            "reviewer": "Critical neu gay data loss. 0 thay doi severity.",
            "security": "SQL Injection va Plaintext password -> Critical.",
            "qa":       "Test fails ho tro severity assessment.",
        },
        "verdict": "Distribution: critical=4, high=3, medium=4, low=1",
        "reasoning": "Dieu chinh severity theo consensus.",
    },
]


# ══════════════════════════════════════════════════════════════
#  DATABASE SIMULATION (dung SQLite in-memory)
# ══════════════════════════════════════════════════════════════
async def setup_demo_database():
    """Khoi tao database SQLite va insert du lieu demo."""
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
    from database.models import Base, ReviewSession, Report, PullRequest, SystemLog, DiscussionRound, AgentConversation

    # Dung file SQLite rieng cho demo
    db_path = os.path.join(ROOT, "demo_week9.db")
    db_url  = f"sqlite+aiosqlite:///{db_path}"

    engine = create_async_engine(db_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return engine, SessionLocal, db_path


# ══════════════════════════════════════════════════════════════
#  MAIN DEMO
# ══════════════════════════════════════════════════════════════
async def run_week9_demo():
    banner = f"""
{C.BOLD}{C.BRIGHT_CYAN}
╔═══════════════════════════════════════════════════════════════════╗
║      DevSecOps Multi-Agent System — TUAN 9 DEMO                 ║
║  GitHub Comment + DB History + System Logs + History API        ║
╚═══════════════════════════════════════════════════════════════════╝
{C.RESET}"""
    print(banner)

    w9logger.section("KHOI DONG DEMO TUAN 9")
    w9logger.info(f"Log file: {w9logger.get_log_file_path()}")
    w9logger.info(f"PR: #{MOCK_PR_INFO['pr_number']} | Repo: {MOCK_PR_INFO['repo_name']}")
    w9logger.separator()

    demo_start = time.time()

    # ════════════════════════════════════════════════
    # BUOC 1: Khoi tao DB va insert du lieu mau
    # ════════════════════════════════════════════════
    w9logger.section("BUOC 1: KHOI TAO DATABASE & INSERT MOCK DATA")
    w9logger.info("Khoi tao SQLite database cho demo...")

    engine, SessionLocal, db_path = await setup_demo_database()
    w9logger.success(f"Database da khoi tao tai: {db_path}")

    from database.models import (
        ReviewSession, Report, PullRequest, SystemLog,
        DiscussionRound, AgentConversation, GitComment
    )

    async with SessionLocal() as db:
        # Insert ReviewSession
        session = ReviewSession(
            pr_number=42,
            pr_title="feat: Them he thong xac thuc nguoi dung",
            pr_url="https://github.com/example/myapp/pull/42",
            repo_name="example/myapp",
            author="developer_nguyen",
            status="completed",
            overall_score=15.0,
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)
        session_id = session.id
        w9logger.db_write("review_sessions", "INSERT", session_id, "PR #42")

        # Insert PullRequest
        pr = PullRequest(
            pr_number=42,
            pr_title="feat: Them he thong xac thuc nguoi dung",
            pr_url="https://github.com/example/myapp/pull/42",
            repo_name="example/myapp",
            author="developer_nguyen",
            base_branch="main",
            head_branch="feature/user-auth",
            pr_status="open",
            platform="github",
            additions=155, deletions=12, changed_files=3,
            review_count=1,
        )
        db.add(pr)
        await db.commit()
        await db.refresh(pr)
        w9logger.db_write("pull_requests", "INSERT", pr.id, "PR #42 [example/myapp]")

        # Insert Report
        report = Report(
            session_id=session_id,
            summary="PR #42: 12 issues xac nhan (4 critical). Score: 15/100. REQUEST CHANGES.",
            full_report=MOCK_REPORT_MARKDOWN,
            total_issues=12, critical_count=4, high_count=3,
            medium_count=4, low_count=1,
            tests_passed=18, tests_failed=1,
            recommendation="REQUEST_CHANGES",
            overall_score_after_discussion=15.0,
            false_positive_count=0,
            sandbox_pass_count=18,
            sandbox_fail_count=1,
        )
        db.add(report)
        await db.commit()
        w9logger.db_write("reports", "INSERT", None, "session_id=" + str(session_id))

        # Insert AgentConversations (mau)
        conv_samples = [
            AgentConversation(session_id=session_id, agent_name="reviewer",
                              role="user", content="Phan tich PR #42...",
                              conversation_type="ai_dialog"),
            AgentConversation(session_id=session_id, agent_name="reviewer",
                              role="assistant",
                              content='{"issues": [...], "code_quality_score": 35}',
                              conversation_type="ai_dialog"),
            AgentConversation(session_id=session_id, agent_name="security",
                              role="user", content="Quet bao mat PR #42...",
                              conversation_type="ai_dialog"),
            AgentConversation(session_id=session_id, agent_name="security",
                              role="assistant",
                              content='{"vulnerabilities": [...], "security_score": 20}',
                              conversation_type="ai_dialog"),
            AgentConversation(session_id=session_id, agent_name="qa",
                              role="user", content="Sinh Unit Test cho PR #42...",
                              conversation_type="ai_dialog"),
        ]
        # Discussion rounds conversations
        for rnd in MOCK_DISCUSSION_ROUNDS:
            for agent, arg in rnd["arguments"].items():
                conv_samples.append(AgentConversation(
                    session_id=session_id,
                    agent_name=agent, role="argument",
                    content=arg,
                    conversation_type="cross_validation" if rnd["round_number"] == 2 else "ai_dialog",
                    round_number=rnd["round_number"],
                ))

        db.add_all(conv_samples)
        await db.commit()
        w9logger.db_write("agent_conversations", "BULK INSERT", None,
                          f"{len(conv_samples)} messages cho session {session_id}")

        # Insert DiscussionRounds
        for r in MOCK_DISCUSSION_ROUNDS:
            dr = DiscussionRound(
                session_id=session_id,
                round_number=r["round_number"],
                topic=r["topic"],
                participants=",".join(r["participants"]),
                arguments_json=json.dumps(r["arguments"], ensure_ascii=False),
                verdict=r["verdict"],
                reasoning=r["reasoning"],
            )
            db.add(dr)
        await db.commit()
        w9logger.db_write("discussion_rounds", "BULK INSERT", None,
                          f"5 rounds cho session {session_id}")

        # Insert SystemLogs mau
        sys_logs = [
            SystemLog(level="INFO", source="orchestrator",
                      event_type="pipeline_start",
                      message="Pipeline DevSecOps bat dau cho PR #42",
                      session_id=session_id, pr_number=42,
                      repo_name="example/myapp"),
            SystemLog(level="INFO", source="reviewer_agent",
                      event_type="agent_run",
                      message="Agent 1 (Reviewer) hoan thanh: 6 issues, score=35",
                      session_id=session_id),
            SystemLog(level="INFO", source="security_agent",
                      event_type="agent_run",
                      message="Agent 2 (Security) hoan thanh: 5 vulns, score=20",
                      session_id=session_id),
            SystemLog(level="INFO", source="sandbox_runner",
                      event_type="sandbox_run",
                      message="Sandbox: 3 suites, 18 passed, 1 failed",
                      session_id=session_id),
            SystemLog(level="INFO", source="discussion_orchestrator",
                      event_type="discussion_complete",
                      message="5 rounds hoan thanh. Confirmed: 12 issues, FP: 0",
                      session_id=session_id),
            SystemLog(level="INFO", source="final_report_generator",
                      event_type="report_generated",
                      message="Final Report: 18,957 chars, 10 sections",
                      session_id=session_id),
        ]
        db.add_all(sys_logs)
        await db.commit()
        w9logger.db_write("system_logs", "BULK INSERT", None,
                          f"{len(sys_logs)} log entries")

    w9logger.success("BUOC 1 HOAN THANH: Du lieu mau da duoc insert vao DB")

    # ════════════════════════════════════════════════
    # BUOC 2: Git Comment Service — Dry Run
    # ════════════════════════════════════════════════
    w9logger.separator()
    w9logger.section("BUOC 2: GIT COMMENT SERVICE — Dry-Run Mode")
    w9logger.info("Gia lap POST Final Report len GitHub PR comment (khong can token that)")
    w9logger.separator()

    service = GitCommentService(
        platform="github",
        token=None,             # Khong co token -> dry-run
        repo="example/myapp",
        dry_run=True,
    )

    # Kiem tra connection
    conn_info = await service.check_connection()
    w9logger.info(f"Connection check: {conn_info}")

    # Post comment (dry-run)
    w9logger.info("Bat dau post Final Report len PR #42...")
    comment_result = await service.post_report(
        pr_number=42,
        report_markdown=MOCK_REPORT_MARKDOWN,
        pr_title="feat: Them he thong xac thuc nguoi dung",
    )

    w9logger.info(f"Ket qua:")
    w9logger.info(f"  success:     {comment_result.success}")
    w9logger.info(f"  platform:    {comment_result.platform}")
    w9logger.info(f"  comment_id:  {comment_result.comment_id}")
    w9logger.info(f"  comment_url: {comment_result.comment_url}")
    w9logger.info(f"  is_dry_run:  {comment_result.is_dry_run}")
    w9logger.info(f"  http_status: {comment_result.http_status}")
    w9logger.info(f"  elapsed_ms:  {comment_result.elapsed_ms}")

    # Luu ket qua vao DB
    async with SessionLocal() as db:
        gc = GitComment(
            session_id=session_id,
            pr_number=42,
            repo_name="example/myapp",
            platform=comment_result.platform,
            comment_id=str(comment_result.comment_id),
            comment_url=comment_result.comment_url,
            is_dry_run=comment_result.is_dry_run,
            success=comment_result.success,
            http_status=comment_result.http_status,
            body_length=comment_result.posted_length,
            original_length=comment_result.original_length,
            truncated=comment_result.truncated,
            elapsed_ms=comment_result.elapsed_ms,
        )
        db.add(gc)

        # Log ket qua vao SystemLog
        from database.models import SystemLog as SL
        sl = SL(
            level="INFO",
            source="git_comment_service",
            event_type="git_api_response",
            message=f"Comment posted (dry-run) | HTTP {comment_result.http_status}",
            details=json.dumps({
                "dry_run": True, "comment_url": comment_result.comment_url,
                "elapsed_ms": comment_result.elapsed_ms,
            }),
            session_id=session_id, pr_number=42,
            repo_name="example/myapp",
            http_method="POST",
            http_url="https://api.github.com/repos/example/myapp/issues/42/comments",
            http_status=comment_result.http_status,
            elapsed_ms=comment_result.elapsed_ms,
        )
        db.add(sl)
        await db.commit()
        w9logger.db_write("git_comments", "INSERT", None, "dry_run=True success=True")
        w9logger.db_write("system_logs", "INSERT", None, "git_api_response")

    w9logger.success("BUOC 2 HOAN THANH: Git Comment da duoc gia lap va luu vao DB")

    # ════════════════════════════════════════════════
    # BUOC 3: History API Simulation — tra cuu DB
    # ════════════════════════════════════════════════
    w9logger.separator()
    w9logger.section("BUOC 3: HISTORY API SIMULATION — Tra cuu lich su")
    w9logger.separator()

    async with SessionLocal() as db:
        from sqlalchemy import select, func, desc
        from database.models import ReviewSession, PullRequest as PR, DiscussionRound as DR, SystemLog as SLog, GitComment as GC, AgentConversation as AC

        # GET /api/history/prs
        w9logger.info(">>> GET /api/history/prs (danh sach Pull Requests)")
        prs = (await db.execute(select(PR).order_by(desc(PR.last_reviewed_at)).limit(10))).scalars().all()
        w9logger.db_read("pull_requests", "ORDER BY last_reviewed_at LIMIT 10", len(prs))
        for pr in prs:
            w9logger.info(f"  PR #{pr.pr_number} | {pr.repo_name} | {pr.pr_status} | review_count={pr.review_count}")

        w9logger.separator()

        # GET /api/history/pr/{id}/conversations
        w9logger.info(f">>> GET /api/history/pr/{session_id}/conversations")
        convs = (await db.execute(
            select(AC).where(AC.session_id == session_id).order_by(AC.created_at)
        )).scalars().all()
        w9logger.db_read("agent_conversations", f"session_id={session_id}", len(convs))
        for c in convs[:5]:
            w9logger.info(f"  [{c.agent_name}][{c.role}] {c.content[:60]}...")

        w9logger.separator()

        # GET /api/history/pr/{id}/discussion
        w9logger.info(f">>> GET /api/history/pr/{session_id}/discussion (5 vong thao luan)")
        rounds = (await db.execute(
            select(DR).where(DR.session_id == session_id).order_by(DR.round_number)
        )).scalars().all()
        w9logger.db_read("discussion_rounds", f"session_id={session_id}", len(rounds))
        for r in rounds:
            w9logger.info(f"  Round {r.round_number}: {r.topic} -> {r.verdict[:60]}")

        w9logger.separator()

        # GET /api/logs (System Logs)
        w9logger.info(">>> GET /api/logs (System Logs audit trail)")
        logs = (await db.execute(
            select(SLog).order_by(desc(SLog.created_at)).limit(20)
        )).scalars().all()
        w9logger.db_read("system_logs", "ORDER BY created_at DESC LIMIT 20", len(logs))
        for lg in logs:
            w9logger.info(f"  [{lg.level}][{lg.source}] {lg.event_type}: {lg.message[:60]}")

        w9logger.separator()

        # GET /api/history/pr/{id}/git-comments
        w9logger.info(f">>> GET /api/history/pr/{session_id}/git-comments")
        gcs = (await db.execute(
            select(GC).where(GC.session_id == session_id)
        )).scalars().all()
        w9logger.db_read("git_comments", f"session_id={session_id}", len(gcs))
        for gc in gcs:
            status_icon = "OK" if gc.success else "FAIL"
            w9logger.info(f"  [{status_icon}] PR #{gc.pr_number} | {gc.platform} | dry_run={gc.is_dry_run} | {gc.comment_url}")

        w9logger.separator()

        # Statistics
        w9logger.info(">>> GET /api/logs/stats")
        total_sessions   = (await db.execute(select(func.count(ReviewSession.id)))).scalar()
        total_prs        = (await db.execute(select(func.count(PR.id)))).scalar()
        total_comments   = (await db.execute(select(func.count(GC.id)))).scalar()
        total_logs_count = (await db.execute(select(func.count(SLog.id)))).scalar()
        total_rounds     = (await db.execute(select(func.count(DR.id)))).scalar()
        w9logger.info(f"  Sessions:          {total_sessions}")
        w9logger.info(f"  Pull Requests:     {total_prs}")
        w9logger.info(f"  Git Comments:      {total_comments}")
        w9logger.info(f"  System Log Entries:{total_logs_count}")
        w9logger.info(f"  Discussion Rounds: {total_rounds}")

    w9logger.success("BUOC 3 HOAN THANH: History API simulation thanh cong")

    # ════════════════════════════════════════════════
    # TONG KET
    # ════════════════════════════════════════════════
    total_elapsed = time.time() - demo_start
    w9logger.separator()
    w9logger.section("TONG KET DEMO TUAN 9")
    w9logger.success(f"Toan bo pipeline Tuan 9 hoan thanh trong {total_elapsed:.1f}s")
    w9logger.separator()
    w9logger.success("1. GitCommentService: Post report len PR comment (dry-run) - OK")
    w9logger.success("2. Database Schema: 4 bang moi (PullRequests, GitComments, SystemLogs, DiscussionRounds)")
    w9logger.success("3. CRUD Operations: upsert_pull_request, save_git_comment, write_system_log, ...")
    w9logger.success("4. History API: 10 endpoints (list, filter, pagination)")
    w9logger.success("5. System Logs: Ghi log day du request/response Git API + DB operations")
    w9logger.separator()

    w9logger.info(f"Log file: {w9logger.get_log_file_path()}")
    w9logger.info(f"Demo DB:  {os.path.join(ROOT, 'demo_week9.db')}")

    # In summary
    print(f"\n{C.BOLD}{C.BRIGHT_GREEN}{'=' * 68}")
    print(f"  TUAN 9 HOAN THANH!")
    print(f"  - Git Comment Service: dry-run OK (HTTP 201 mock)")
    print(f"  - Database: {total_sessions} sessions, {total_prs} PRs, {total_logs_count} logs")
    print(f"  - History APIs: 10 endpoints san sang")
    print(f"  - Log file: {w9logger.get_log_file_path()}")
    print(f"{'=' * 68}{C.RESET}\n")

    # Print API endpoints guide
    print(f"{C.BOLD}{C.BRIGHT_CYAN}API Endpoints (sau khi chay: python backend/main.py):{C.RESET}")
    endpoints = [
        ("GET",  "/api/history/prs",                             "Danh sach PRs (filter: repo, status, author)"),
        ("GET",  "/api/history/prs/{owner}/{repo}/{pr_number}",  "Lich su day du cua mot PR"),
        ("GET",  "/api/history/pr/{session_id}/conversations",   "Lich su hoi thoai Agent (filter: agent, type)"),
        ("GET",  "/api/history/pr/{session_id}/issues",          "Issues sau thao luan cheo (filter: type, sev)"),
        ("GET",  "/api/history/pr/{session_id}/discussion",      "5 vong thao luan cheo"),
        ("GET",  "/api/history/pr/{session_id}/report",          "Final Report (json|markdown)"),
        ("GET",  "/api/history/pr/{session_id}/git-comments",    "Lich su comment GitHub"),
        ("GET",  "/api/logs",                                    "System Logs (filter: level, source, event)"),
        ("GET",  "/api/logs/stats",                              "Thong ke tong quan he thong"),
        ("POST", "/api/git/post-comment",                        "Post Final Report len GitHub PR"),
        ("GET",  "/api/git/check-connection",                    "Kiem tra ket noi GitHub API"),
    ]
    for method, path, desc in endpoints:
        color = C.BRIGHT_GREEN if method == "GET" else C.BRIGHT_YELLOW
        print(f"  {color}{C.BOLD}{method:<5}{C.RESET} {C.BRIGHT_CYAN}{path:<52}{C.RESET} {desc}")

    print()

    await engine.dispose()


# ══════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print(f"\n{C.BOLD}{C.BRIGHT_YELLOW}Khoi dong Demo Tuan 9...{C.RESET}\n")

    for d in ["logs", "reports"]:
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)

    try:
        asyncio.run(run_week9_demo())
    except KeyboardInterrupt:
        print(f"\n{C.BRIGHT_RED}Demo bi dung boi nguoi dung.{C.RESET}")
        sys.exit(0)
    except Exception as e:
        print(f"\n{C.BRIGHT_RED}Loi: {e}{C.RESET}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
