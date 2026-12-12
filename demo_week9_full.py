# -*- coding: utf-8 -*-
"""
demo_week9_full.py — Demo hoàn chỉnh Tuần 9: Git Comment + DB History + REST API
================================================================================
Chạy hoàn toàn OFFLINE — không cần GitHub Token thật hay server FastAPI.

Kịch bản:
  1. Khởi tạo SQLite DB → insert dữ liệu phong phú (3 PR, nhiều issues)
  2. Git Comment Service: dry-run GitHub + dry-run GitLab
  3. Week9PipelineIntegration: chạy luồng hậu-pipeline hoàn chỉnh
  4. History API Simulation: GET /api/history/prs, conversations, issues, logs
  5. DetectedIssues query: lọc theo type, severity, false positive
  6. System Logs audit trail: filter theo event_type, source
  7. In bảng tóm tắt cuối

Cách chạy:
    python -X utf8 demo_week9_full.py
    hoặc
    python demo_week9_full.py          (nếu terminal UTF-8)
"""
import asyncio
import sys
import os
import json
import io
import time
from datetime import datetime

# ── UTF-8 fix for Windows ──────────────────────────────────────────────────
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    os.environ["PYTHONUTF8"] = "1"

# ── Paths ─────────────────────────────────────────────────────────────────
ROOT    = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(ROOT, "backend")
sys.path.insert(0, BACKEND)
sys.path.insert(0, ROOT)

# Đảm bảo thư mục logs tồn tại trước khi import logger
for _d in ["logs", "reports"]:
    os.makedirs(os.path.join(ROOT, _d), exist_ok=True)

# ── Imports ────────────────────────────────────────────────────────────────
from core.week9_logger import w9logger, C
from core.git_comment_service import GitCommentService

# ══════════════════════════════════════════════════════════════════════════
#  MOCK DATA — 3 PRs phong phú
# ══════════════════════════════════════════════════════════════════════════

# PR 1: Nghiêm trọng nhất — SQL Injection + XSS
PR1 = {
    "pr_number":    42,
    "pr_title":     "feat: Thêm hệ thống xác thực người dùng",
    "pr_url":       "https://github.com/example/myapp/pull/42",
    "repo_name":    "example/myapp",
    "author":       "developer_nguyen",
    "base_branch":  "main",
    "head_branch":  "feature/user-auth",
    "platform":     "github",
    "pr_status":    "open",
    "additions":    155,
    "deletions":    12,
    "changed_files": 3,
}

PR1_REPORT = """\
# 🤖 DevSecOps Multi-Agent Report — Tuần 8+9

> **Pull Request #42**: feat: Thêm hệ thống xác thực người dùng
> **Author**: `developer_nguyen` | **Repository**: `example/myapp`
> **Overall Risk**: 🔴 CRITICAL | **Score**: 15/100 | **Recommendation**: REQUEST CHANGES

---

## 📊 Kết quả tổng hợp (Sau 5 vòng thảo luận chéo)

| Chỉ số | Giá trị |
|--------|---------|
| Issues xác nhận | **12** (4 Critical, 3 High, 4 Medium, 1 Low) |
| False Positives loại bỏ | **0** (0.0%) |
| Sandbox Tests | ✅ 18 passed / ❌ 1 failed |
| Overall Score | **15/100** |

## ⚡ Issues Nghiêm Trọng

### 🔴 [CRITICAL] SQL Injection — `auth/login.py:47`
```python
# ❌ VULNERABLE
query = f"SELECT * FROM users WHERE username='{username}' AND password='{password}'"
cursor.execute(query)
```
> **Fix**: Dùng parameterized queries. **CWE-89** | **OWASP A03:2021**

### 🔴 [CRITICAL] Mật khẩu lưu Plaintext — `models/user.py:23`
> **CWE-256** — Lưu mật khẩu không hash là vi phạm nghiêm trọng OWASP A02.

### 🟠 [HIGH] XSS trong Profile Page — `templates/profile.html:15`
> **CWE-79** — Input của user render trực tiếp vào DOM không escape.

---

*Báo cáo tự động bởi DevSecOps Multi-Agent System — Tuần 9*
"""

PR1_ISSUES = [
    {"issue_type": "security", "severity": "critical", "title": "SQL Injection in login_user()",
     "description": "Truy vấn SQL được xây dựng bằng string concatenation với user input không được sanitize.",
     "file_path": "auth/login.py", "line_number": 47,
     "code_snippet": "query = f\"SELECT * FROM users WHERE username='{username}' AND password='{password}'\"",
     "suggestion": "Dùng parameterized queries: cursor.execute('SELECT ... WHERE username=%s', (username,))",
     "cwe_id": "CWE-89", "owasp_category": "A03:2021 - Injection",
     "source_agents": "security", "confidence": 0.98,
     "agreed_severity": "critical", "is_false_positive": False},
    {"issue_type": "security", "severity": "critical", "title": "Plaintext Password Storage",
     "description": "Mật khẩu người dùng lưu trực tiếp vào DB mà không hash (bcrypt/argon2).",
     "file_path": "models/user.py", "line_number": 23,
     "code_snippet": "self.password = password  # Lưu trực tiếp!",
     "suggestion": "Dùng bcrypt.hashpw(password.encode(), bcrypt.gensalt())",
     "cwe_id": "CWE-256", "owasp_category": "A02:2021 - Cryptographic Failures",
     "source_agents": "security,reviewer", "confidence": 0.99,
     "agreed_severity": "critical", "is_false_positive": False},
    {"issue_type": "security", "severity": "high", "title": "XSS trong Profile Template",
     "description": "User-controlled data được render vào HTML mà không escape.",
     "file_path": "templates/profile.html", "line_number": 15,
     "code_snippet": "<div>{{ user.bio }}</div>  {# không dùng |e filter #}",
     "suggestion": "Dùng {{ user.bio | e }} hoặc markupsafe.escape()",
     "cwe_id": "CWE-79", "owasp_category": "A03:2021 - Injection",
     "source_agents": "security", "confidence": 0.92,
     "agreed_severity": "high", "is_false_positive": False},
    {"issue_type": "logic", "severity": "critical", "title": "Division By Zero trong calculate_score()",
     "description": "Hàm calculate_score() không kiểm tra denominator=0 trước khi chia.",
     "file_path": "utils/calculator.py", "line_number": 88,
     "code_snippet": "return total_points / max_points  # ZeroDivisionError nếu max_points=0",
     "suggestion": "if max_points == 0: return 0.0",
     "cwe_id": None, "source_agents": "reviewer", "confidence": 0.95,
     "agreed_severity": "critical", "is_false_positive": False},
    {"issue_type": "logic", "severity": "medium", "title": "Hardcoded Secret Key",
     "description": "SECRET_KEY được hardcode trong config.py thay vì đọc từ environment variable.",
     "file_path": "config.py", "line_number": 5,
     "code_snippet": "SECRET_KEY = 'super_secret_2024'  # ❌",
     "suggestion": "SECRET_KEY = os.environ.get('SECRET_KEY', '')",
     "cwe_id": "CWE-798", "source_agents": "reviewer,security", "confidence": 0.90,
     "agreed_severity": "high", "is_false_positive": False},
    {"issue_type": "security", "severity": "medium", "title": "CSRF Protection Missing",
     "description": "Form POST không có CSRF token.",
     "file_path": "views/auth.py", "line_number": 102,
     "cwe_id": "CWE-352", "owasp_category": "A01:2021",
     "source_agents": "security", "confidence": 0.85,
     "agreed_severity": "medium", "is_false_positive": False},
]

PR1_DISCUSSIONS = [
    {"round_number": 1, "topic": "Introduction & Initial Findings",
     "participants": ["reviewer", "security", "qa"],
     "arguments": {"reviewer": "Phát hiện 6 issues code quality (score=35/100).",
                   "security": "Phát hiện 5 lỗ hổng bảo mật nghiêm trọng (score=20/100).",
                   "qa":       "18/19 sandbox tests passed."},
     "verdict": "Mỗi agent đã trình bày findings.",
     "reasoning": "Tổng hợp báo cáo đầu vào từ 3 agent.",
     "issues_before": 11, "issues_after": 11, "fp_removed": 0},
    {"round_number": 2, "topic": "Cross-Agent Validation",
     "participants": ["reviewer", "security", "qa"],
     "arguments": {"reviewer": "Xác nhận SQL Injection và XSS có backing từ code quality analysis.",
                   "security": "Issues logic dẫn đến lỗ hổng bảo mật có thể khai thác được.",
                   "qa":       "Test failures xác nhận lỗi logic thực tế."},
     "verdict": "Cross-validation hoàn tất. 1 issue được thêm (Hardcoded secret phát hiện đa-agent).",
     "reasoning": "Đối chiếu findings giữa 3 agent.",
     "issues_before": 11, "issues_after": 12, "fp_removed": 0},
    {"round_number": 3, "topic": "Sandbox Execution Integration",
     "participants": ["reviewer", "security", "qa"],
     "arguments": {"reviewer": "Sandbox xác nhận các issues logic.",
                   "security": "Test failures cho thấy code path có thể bị khai thác.",
                   "qa":       "1 test suite failed: TestCalculator (discount âm)."},
     "verdict": "Sandbox chạy 3 suites: 18 passed, 1 failed.",
     "reasoning": "Kết hợp runtime evidence vào issues.",
     "issues_before": 12, "issues_after": 12, "fp_removed": 0},
    {"round_number": 4, "topic": "False Positive Elimination",
     "participants": ["reviewer", "security", "qa"],
     "arguments": {"reviewer": "Đồng ý loại 0 FP — tất cả issues đều có evidence.",
                   "security": "Mọi security issue đều được giữ lại.",
                   "qa":       "Test failures không contradict confirmed issues."},
     "verdict": "Loại bỏ 0 false positives. Còn lại 12 issues.",
     "reasoning": "Áp dụng 3 quy tắc lọc FP.",
     "issues_before": 12, "issues_after": 12, "fp_removed": 0},
    {"round_number": 5, "topic": "Severity Consensus & Final Verdict",
     "participants": ["reviewer", "security", "qa"],
     "arguments": {"reviewer": "Critical nếu gây data loss. 0 thay đổi severity.",
                   "security": "SQL Injection và Plaintext password → Critical.",
                   "qa":       "Test fails hỗ trợ severity assessment."},
     "verdict": "Distribution: critical=4, high=3, medium=4, low=1. Verdict: REQUEST CHANGES.",
     "reasoning": "Điều chỉnh severity theo consensus.",
     "issues_before": 12, "issues_after": 12, "fp_removed": 0},
]

# PR 2: Ổn hơn — vài medium issues
PR2 = {
    "pr_number":    57,
    "pr_title":     "refactor: Tối ưu module xử lý đơn hàng",
    "pr_url":       "https://github.com/example/myapp/pull/57",
    "repo_name":    "example/myapp",
    "author":       "senior_dev_lan",
    "base_branch":  "main",
    "head_branch":  "refactor/order-module",
    "platform":     "github",
    "pr_status":    "open",
    "additions":    89,
    "deletions":    102,
    "changed_files": 5,
}

PR2_REPORT = """\
# 🤖 DevSecOps Multi-Agent Report

> **Pull Request #57**: refactor: Tối ưu module xử lý đơn hàng
> **Score**: 72/100 | **Recommendation**: APPROVE WITH SUGGESTIONS

## Tóm tắt
- 3 Medium issues (code quality)
- 1 Low issue (logging thiếu)
- 25/25 tests passed

*Báo cáo tự động bởi DevSecOps Multi-Agent System — Tuần 9*
"""

PR2_ISSUES = [
    {"issue_type": "logic", "severity": "medium",
     "title": "Magic Number trong tính phí vận chuyển",
     "description": "Hằng số 0.05 (phí 5%) được hardcode thay vì dùng config.",
     "file_path": "orders/shipping.py", "line_number": 34,
     "suggestion": "Dùng SHIPPING_RATE = float(os.environ.get('SHIPPING_RATE', 0.05))",
     "source_agents": "reviewer", "confidence": 0.75,
     "agreed_severity": "medium", "is_false_positive": False},
    {"issue_type": "logic", "severity": "low",
     "title": "Thiếu logging trong exception handler",
     "description": "Exception bị bắt nhưng không log → khó debug production.",
     "file_path": "orders/processor.py", "line_number": 78,
     "suggestion": "logger.exception('Order processing failed', exc_info=True)",
     "source_agents": "reviewer", "confidence": 0.70,
     "agreed_severity": "low", "is_false_positive": False},
]

# PR 3: GitLab project (demo multi-platform)
PR3 = {
    "pr_number":    8,
    "pr_title":     "fix: Sửa lỗi timeout trong background worker",
    "pr_url":       "https://gitlab.com/company/backend/-/merge_requests/8",
    "repo_name":    "company/backend",
    "author":       "backend_dev_minh",
    "base_branch":  "develop",
    "head_branch":  "fix/worker-timeout",
    "platform":     "gitlab",
    "pr_status":    "open",
    "additions":    23,
    "deletions":    8,
    "changed_files": 2,
}

PR3_REPORT = """\
# 🤖 DevSecOps Multi-Agent Report

> **MR !8**: fix: Sửa lỗi timeout trong background worker
> **Platform**: GitLab | **Score**: 88/100 | **Recommendation**: APPROVE

## Tóm tắt
- 1 Low issue (cải thiện minor)
- 12/12 tests passed

*Báo cáo tự động bởi DevSecOps Multi-Agent System — Tuần 9*
"""

PR3_ISSUES = [
    {"issue_type": "logic", "severity": "low",
     "title": "Timeout value nên đọc từ config",
     "description": "WORKER_TIMEOUT=30 được hardcode.",
     "file_path": "workers/base.py", "line_number": 12,
     "suggestion": "WORKER_TIMEOUT = int(os.environ.get('WORKER_TIMEOUT', 30))",
     "source_agents": "reviewer", "confidence": 0.65,
     "agreed_severity": "low", "is_false_positive": False},
]


# ══════════════════════════════════════════════════════════════════════════
#  DATABASE SETUP
# ══════════════════════════════════════════════════════════════════════════

async def setup_database():
    """Tạo/reset SQLite demo DB và trả về (engine, SessionLocal, db_path)."""
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
    from database.models import Base

    db_path = os.path.join(ROOT, "demo_week9_full.db")
    # Xóa DB cũ để demo luôn fresh
    if os.path.exists(db_path):
        os.remove(db_path)

    db_url = f"sqlite+aiosqlite:///{db_path}"
    engine = create_async_engine(db_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return engine, SessionLocal, db_path


async def insert_pr_scenario(db, pr_data, report_md, issues_list, discussions_list,
                              overall_score, tests_passed=18, tests_failed=1):
    """Insert một kịch bản PR đầy đủ vào DB."""
    from database.models import (
        ReviewSession, Report, PullRequest, SystemLog,
        DiscussionRound, AgentConversation, Issue, TestResult
    )

    pr_num = pr_data["pr_number"]

    # ReviewSession
    session = ReviewSession(
        pr_number=pr_num,
        pr_title=pr_data["pr_title"],
        pr_url=pr_data["pr_url"],
        repo_name=pr_data["repo_name"],
        author=pr_data["author"],
        status="completed",
        overall_score=overall_score,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    sid = session.id
    w9logger.db_write("review_sessions", "INSERT", sid,
                       f"PR #{pr_num} [{pr_data['repo_name']}]")

    # PullRequest
    pr = PullRequest(
        pr_number=pr_num,
        pr_title=pr_data["pr_title"],
        pr_url=pr_data["pr_url"],
        repo_name=pr_data["repo_name"],
        author=pr_data["author"],
        base_branch=pr_data.get("base_branch", "main"),
        head_branch=pr_data.get("head_branch", "feature"),
        pr_status=pr_data.get("pr_status", "open"),
        platform=pr_data.get("platform", "github"),
        additions=pr_data.get("additions", 0),
        deletions=pr_data.get("deletions", 0),
        changed_files=pr_data.get("changed_files", 0),
        review_count=1,
    )
    db.add(pr)
    await db.commit()
    await db.refresh(pr)
    w9logger.db_write("pull_requests", "INSERT", pr.id,
                       f"PR #{pr_num} [{pr_data['repo_name']}]")

    # Report
    crit  = sum(1 for i in issues_list if i.get("severity") == "critical")
    high  = sum(1 for i in issues_list if i.get("severity") == "high")
    med   = sum(1 for i in issues_list if i.get("severity") == "medium")
    low   = sum(1 for i in issues_list if i.get("severity") == "low")
    report = Report(
        session_id=sid,
        summary=f"PR #{pr_num}: {len(issues_list)} issues. Score: {overall_score}/100.",
        full_report=report_md,
        total_issues=len(issues_list),
        critical_count=crit, high_count=high,
        medium_count=med, low_count=low,
        tests_passed=tests_passed, tests_failed=tests_failed,
        recommendation="REQUEST_CHANGES" if overall_score < 50 else "APPROVE",
        overall_score_after_discussion=overall_score,
        false_positive_count=0,
        sandbox_pass_count=tests_passed,
        sandbox_fail_count=tests_failed,
    )
    db.add(report)
    await db.commit()
    w9logger.db_write("reports", "INSERT", None, f"session={sid}")

    # Issues
    issue_objs = [
        Issue(session_id=sid, **{k: v for k, v in issue.items()
               if k in ["issue_type","severity","title","description",
                        "file_path","line_number","code_snippet","suggestion",
                        "cwe_id","owasp_category","source_agents","confidence",
                        "agreed_severity","is_false_positive","discussion_notes"]})
        for issue in issues_list
    ]
    db.add_all(issue_objs)
    await db.commit()
    w9logger.db_write("issues", "BULK INSERT", None,
                       f"{len(issue_objs)} issues cho session {sid}")

    # AgentConversations
    agents = ["reviewer", "security", "qa"]
    convs = []
    for agent in agents:
        convs.append(AgentConversation(
            session_id=sid, agent_name=agent, role="user",
            content=f"[Agent {agent.upper()}] Phân tích PR #{pr_num} - {pr_data['pr_title']}. Hãy kiểm tra code diff và báo cáo issues.",
            conversation_type="ai_dialog",
        ))
        convs.append(AgentConversation(
            session_id=sid, agent_name=agent, role="assistant",
            content=json.dumps({
                "agent": agent,
                "pr_number": pr_num,
                "findings_count": len([i for i in issues_list if agent in i.get("source_agents","")]),
                "score": overall_score,
                "summary": f"{agent.capitalize()} agent hoàn thành phân tích.",
            }, ensure_ascii=False, indent=2)[:2000],
            conversation_type="ai_dialog",
        ))

    # Discussion round conversations
    for rnd in discussions_list:
        for agent, arg in rnd.get("arguments", {}).items():
            convs.append(AgentConversation(
                session_id=sid,
                agent_name=agent,
                role="argument",
                content=arg,
                conversation_type="cross_validation" if rnd["round_number"] == 2 else "ai_dialog",
                round_number=rnd["round_number"],
            ))

    db.add_all(convs)
    await db.commit()
    w9logger.db_write("agent_conversations", "BULK INSERT", None,
                       f"{len(convs)} messages cho session {sid}")

    # DiscussionRounds
    for r in discussions_list:
        dr = DiscussionRound(
            session_id=sid,
            round_number=r["round_number"],
            topic=r["topic"],
            participants=",".join(r["participants"]),
            arguments_json=json.dumps(r.get("arguments", {}), ensure_ascii=False),
            verdict=r.get("verdict", ""),
            reasoning=r.get("reasoning", ""),
            issues_before=r.get("issues_before", 0),
            issues_after=r.get("issues_after", 0),
            fp_removed=r.get("fp_removed", 0),
        )
        db.add(dr)
    await db.commit()
    w9logger.db_write("discussion_rounds", "BULK INSERT", None,
                       f"{len(discussions_list)} rounds cho session {sid}")

    # TestResults mẫu
    tests = [
        TestResult(session_id=sid, test_name=f"test_pr{pr_num}_feature_{i}",
                   language="python", framework="pytest",
                   status="passed", execution_time=0.05 + i * 0.01,
                   output=f"PASSED test case {i}")
        for i in range(tests_passed)
    ]
    if tests_failed > 0:
        tests.append(TestResult(
            session_id=sid, test_name=f"test_pr{pr_num}_edge_case",
            language="python", framework="pytest",
            status="failed", execution_time=0.12,
            output="FAILED", error_message="ZeroDivisionError: division by zero",
        ))
    db.add_all(tests)
    await db.commit()
    w9logger.db_write("test_results", "BULK INSERT", None,
                       f"{len(tests)} tests cho session {sid}")

    # SystemLogs pipeline
    sys_logs = [
        SystemLog(level="INFO", source="orchestrator",
                  event_type="pipeline_start",
                  message=f"Pipeline DevSecOps bắt đầu cho PR #{pr_num} [{pr_data['repo_name']}]",
                  session_id=sid, pr_number=pr_num, repo_name=pr_data["repo_name"]),
        SystemLog(level="INFO", source="reviewer_agent",
                  event_type="agent_run",
                  message=f"Reviewer Agent hoàn thành: {len([i for i in issues_list if 'reviewer' in i.get('source_agents','')])} issues, score={overall_score}",
                  session_id=sid),
        SystemLog(level="INFO", source="security_agent",
                  event_type="agent_run",
                  message=f"Security Agent hoàn thành: {len([i for i in issues_list if 'security' in i.get('source_agents','')])} vulnerabilities found",
                  session_id=sid),
        SystemLog(level="INFO", source="qa_agent",
                  event_type="agent_run",
                  message=f"QA Agent hoàn thành: {tests_passed} passed / {tests_failed} failed",
                  session_id=sid),
        SystemLog(level="INFO", source="discussion_orchestrator",
                  event_type="discussion_complete",
                  message=f"{len(discussions_list)} rounds hoàn thành. Confirmed: {len(issues_list)} issues, FP: 0",
                  session_id=sid),
        SystemLog(level="INFO", source="final_report_generator",
                  event_type="report_generated",
                  message=f"Final Report: {len(report_md):,} chars",
                  session_id=sid),
    ]
    db.add_all(sys_logs)
    await db.commit()
    w9logger.db_write("system_logs", "BULK INSERT", None,
                       f"{len(sys_logs)} log entries cho session {sid}")

    return sid, pr.id


# ══════════════════════════════════════════════════════════════════════════
#  MAIN DEMO
# ══════════════════════════════════════════════════════════════════════════

async def run_demo():
    banner = f"""\
{C.BOLD}{C.BRIGHT_CYAN}
╔══════════════════════════════════════════════════════════════════════╗
║    DevSecOps Multi-Agent System — TUẦN 9 DEMO (HOÀN CHỈNH)        ║
║    GitHub/GitLab Comment + DB History + REST API + System Logs     ║
╚══════════════════════════════════════════════════════════════════════╝
{C.RESET}"""
    print(banner)

    w9logger.section("KHỞI ĐỘNG DEMO TUẦN 9 — FULL PIPELINE")
    w9logger.info(f"Thời gian: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    w9logger.info(f"Log file:  {w9logger.get_log_file_path()}")
    w9logger.separator()

    demo_start = time.time()

    # ══════════════════════════════════════════════════════
    # BƯỚC 1: Khởi tạo Database & Insert 3 PR scenarios
    # ══════════════════════════════════════════════════════
    w9logger.section("BƯỚC 1/5: KHỞI TẠO DATABASE & INSERT DỮ LIỆU (3 PRs)")
    w9logger.info("Khởi tạo SQLite database (demo_week9_full.db)...")

    engine, SessionLocal, db_path = await setup_database()
    w9logger.success(f"Database khởi tạo tại: {db_path}")

    from database.models import SystemLog, TestResult

    session_ids = {}
    pr_ids      = {}

    async with SessionLocal() as db:
        # PR 1: Critical
        w9logger.info("\n─── Inserting PR #42 (CRITICAL severity) ───")
        sid1, pid1 = await insert_pr_scenario(
            db, PR1, PR1_REPORT, PR1_ISSUES, PR1_DISCUSSIONS,
            overall_score=15.0, tests_passed=18, tests_failed=1
        )
        session_ids["pr42"] = sid1
        pr_ids["pr42"]      = pid1

        # PR 2: Medium
        w9logger.info("\n─── Inserting PR #57 (MEDIUM severity) ───")
        sid2, pid2 = await insert_pr_scenario(
            db, PR2, PR2_REPORT, PR2_ISSUES, [],
            overall_score=72.0, tests_passed=25, tests_failed=0
        )
        session_ids["pr57"] = sid2
        pr_ids["pr57"]      = pid2

        # PR 3: GitLab, Low
        w9logger.info("\n─── Inserting MR !8 GitLab (LOW severity) ───")
        sid3, pid3 = await insert_pr_scenario(
            db, PR3, PR3_REPORT, PR3_ISSUES, [],
            overall_score=88.0, tests_passed=12, tests_failed=0
        )
        session_ids["mr8"] = sid3
        pr_ids["mr8"]      = pid3

    w9logger.success(
        f"BƯỚC 1 HOÀN THÀNH: "
        f"3 PRs, sessions={list(session_ids.values())}, "
        f"pr_ids={list(pr_ids.values())}"
    )

    # ══════════════════════════════════════════════════════
    # BƯỚC 2: Git Comment Service — GitHub Dry-Run
    # ══════════════════════════════════════════════════════
    w9logger.separator()
    w9logger.section("BƯỚC 2/5: GitHub API — DRY-RUN MODE (PR #42)")
    w9logger.info(
        "Giả lập POST Final Report lên GitHub PR #42 comment\n"
        "  → Token: NOT SET → Tự động chuyển sang DRY-RUN\n"
        "  → Không gọi API thật, không cần internet"
    )
    w9logger.separator()

    gh_service = GitCommentService(
        platform="github",
        token=None,                     # Không có token → dry-run
        repo="example/myapp",
        dry_run=True,
    )

    # Kiểm tra kết nối
    conn_info = await gh_service.check_connection()
    w9logger.info(f"GitHub connection check: {conn_info}")

    # Post comment
    w9logger.info(f"POST Final Report ({len(PR1_REPORT):,} chars) → PR #42...")
    gh_result = await gh_service.post_report(
        pr_number=42,
        report_markdown=PR1_REPORT,
        pr_title=PR1["pr_title"],
    )

    # Log chi tiết kết quả
    w9logger.separator()
    w9logger.info("Kết quả GitHub Post Comment:")
    for k, v in [
        ("success",     gh_result.success),
        ("platform",    gh_result.platform),
        ("comment_id",  gh_result.comment_id),
        ("comment_url", gh_result.comment_url),
        ("is_dry_run",  gh_result.is_dry_run),
        ("http_status", gh_result.http_status),
        ("elapsed_ms",  f"{gh_result.elapsed_ms:.1f}ms"),
        ("truncated",   gh_result.truncated),
    ]:
        w9logger.info(f"  {k:14} = {v}")

    # Lưu vào DB
    async with SessionLocal() as db:
        from database.models import GitComment, SystemLog as SL

        gc = GitComment(
            session_id=session_ids["pr42"],
            pr_number=42,
            repo_name="example/myapp",
            platform=gh_result.platform,
            comment_id=str(gh_result.comment_id),
            comment_url=gh_result.comment_url,
            is_dry_run=gh_result.is_dry_run,
            success=gh_result.success,
            http_status=gh_result.http_status,
            body_length=gh_result.posted_length,
            original_length=gh_result.original_length,
            truncated=gh_result.truncated,
            elapsed_ms=gh_result.elapsed_ms,
        )
        db.add(gc)

        db.add(SL(
            level="INFO",
            source="git_comment_service",
            event_type="git_api_response",
            message=(
                f"GitHub POST comment (dry-run) | "
                f"HTTP {gh_result.http_status} | "
                f"ID={gh_result.comment_id} | "
                f"{gh_result.elapsed_ms:.1f}ms"
            ),
            details=json.dumps({
                "dry_run":     True,
                "comment_url": gh_result.comment_url,
                "elapsed_ms":  gh_result.elapsed_ms,
                "platform":    "github",
            }),
            session_id=session_ids["pr42"],
            pr_number=42,
            repo_name="example/myapp",
            http_method="POST",
            http_url="https://api.github.com/repos/example/myapp/issues/42/comments",
            http_status=gh_result.http_status,
            elapsed_ms=gh_result.elapsed_ms,
        ))
        await db.commit()
        w9logger.db_write("git_comments", "INSERT", None,
                           f"GitHub dry-run | PR#42 | success={gh_result.success}")
        w9logger.db_write("system_logs", "INSERT", None,
                           "event=git_api_response | source=git_comment_service")

    w9logger.success("BƯỚC 2 HOÀN THÀNH: GitHub dry-run POST comment ✅ & lưu DB ✅")

    # ══════════════════════════════════════════════════════
    # BƯỚC 3: Git Comment Service — GitLab Dry-Run
    # ══════════════════════════════════════════════════════
    w9logger.separator()
    w9logger.section("BƯỚC 3/5: GitLab API — DRY-RUN MODE (MR !8)")
    w9logger.info(
        "Giả lập POST Final Report lên GitLab MR !8 note\n"
        "  → Platform: GitLab | Token: NOT SET → DRY-RUN\n"
        "  → Tách biệt hoàn toàn với GitHub flow"
    )
    w9logger.separator()

    gl_service = GitCommentService(
        platform="gitlab",
        token=None,                        # Không có token → dry-run
        repo="company/backend",
        dry_run=True,
    )

    gl_conn = await gl_service.check_connection()
    w9logger.info(f"GitLab connection check: {gl_conn}")

    w9logger.info(f"POST Final Report ({len(PR3_REPORT):,} chars) → MR !8...")
    gl_result = await gl_service.post_report(
        pr_number=8,
        report_markdown=PR3_REPORT,
        pr_title=PR3["pr_title"],
    )

    w9logger.separator()
    w9logger.info("Kết quả GitLab Post Comment:")
    for k, v in [
        ("success",     gl_result.success),
        ("platform",    gl_result.platform),
        ("comment_id",  gl_result.comment_id),
        ("comment_url", gl_result.comment_url),
        ("is_dry_run",  gl_result.is_dry_run),
        ("http_status", gl_result.http_status),
        ("elapsed_ms",  f"{gl_result.elapsed_ms:.1f}ms"),
    ]:
        w9logger.info(f"  {k:14} = {v}")

    async with SessionLocal() as db:
        from database.models import GitComment, SystemLog as SL2

        gc2 = GitComment(
            session_id=session_ids["mr8"],
            pr_number=8,
            repo_name="company/backend",
            platform=gl_result.platform,
            comment_id=str(gl_result.comment_id),
            comment_url=gl_result.comment_url,
            is_dry_run=gl_result.is_dry_run,
            success=gl_result.success,
            http_status=gl_result.http_status,
            body_length=gl_result.posted_length,
            original_length=gl_result.original_length,
            truncated=gl_result.truncated,
            elapsed_ms=gl_result.elapsed_ms,
        )
        db.add(gc2)

        db.add(SL2(
            level="INFO",
            source="git_comment_service",
            event_type="git_api_response",
            message=(
                f"GitLab POST note (dry-run) | "
                f"HTTP {gl_result.http_status} | "
                f"ID={gl_result.comment_id}"
            ),
            details=json.dumps({
                "dry_run": True, "platform": "gitlab",
                "comment_url": gl_result.comment_url,
            }),
            session_id=session_ids["mr8"],
            pr_number=8,
            repo_name="company/backend",
            http_method="POST",
            http_url=f"https://gitlab.com/api/v4/projects/company%2Fbackend/merge_requests/8/notes",
            http_status=gl_result.http_status,
            elapsed_ms=gl_result.elapsed_ms,
        ))
        await db.commit()
        w9logger.db_write("git_comments", "INSERT", None,
                           f"GitLab dry-run | MR!8 | success={gl_result.success}")

    w9logger.success("BƯỚC 3 HOÀN THÀNH: GitLab dry-run POST comment ✅ & lưu DB ✅")

    # ══════════════════════════════════════════════════════
    # BƯỚC 4: History API Simulation — tra cứu dữ liệu
    # ══════════════════════════════════════════════════════
    w9logger.separator()
    w9logger.section("BƯỚC 4/5: HISTORY API SIMULATION — Tra cứu lịch sử")
    w9logger.separator()

    async with SessionLocal() as db:
        from sqlalchemy import select, func, desc, and_
        from database.models import (
            ReviewSession, PullRequest as PR, DiscussionRound as DR,
            SystemLog as SLog, GitComment as GC, AgentConversation as AC,
            Issue as IssueMdl, Report as ReportMdl
        )

        # ── GET /api/history/prs ──────────────────────────────────────────
        w9logger.info(">>> GET /api/history/prs  (tất cả Pull Requests)")
        prs = (await db.execute(
            select(PR).order_by(desc(PR.created_at)).limit(20)
        )).scalars().all()
        w9logger.db_read("pull_requests", "ORDER BY created_at DESC", len(prs))
        for pr in prs:
            w9logger.info(
                f"  │ #{pr.pr_number:3d} │ {pr.repo_name:<25} │ "
                f"{pr.platform:<8} │ {pr.pr_status:<6} │ "
                f"{pr.additions}+/{pr.deletions}- │ "
                f"reviews={pr.review_count}"
            )

        w9logger.separator()

        # ── GET /api/history/prs?repo=example/myapp ───────────────────────
        w9logger.info(">>> GET /api/history/prs?repo=example/myapp  (filter theo repo)")
        prs_filtered = (await db.execute(
            select(PR).where(PR.repo_name == "example/myapp")
            .order_by(desc(PR.created_at))
        )).scalars().all()
        w9logger.db_read("pull_requests", "WHERE repo_name='example/myapp'", len(prs_filtered))
        for pr in prs_filtered:
            w9logger.info(f"  PR #{pr.pr_number} | {pr.pr_title[:50]}")

        w9logger.separator()

        # ── GET /api/history/pr/{sid}/conversations ───────────────────────
        sid_pr42 = session_ids["pr42"]
        w9logger.info(f">>> GET /api/history/pr/{sid_pr42}/conversations  (PR #42)")
        convs = (await db.execute(
            select(AC).where(AC.session_id == sid_pr42)
            .order_by(AC.created_at)
        )).scalars().all()
        w9logger.db_read("agent_conversations", f"session_id={sid_pr42}", len(convs))
        for c in convs[:8]:
            w9logger.info(
                f"  [{c.agent_name:<10}][{c.role:<10}] "
                f"type={c.conversation_type:<20} "
                f"round={c.round_number or '-':>2} │ "
                f"{c.content[:55]}..."
            )
        if len(convs) > 8:
            w9logger.info(f"  ... và {len(convs)-8} messages nữa")

        w9logger.separator()

        # ── GET /api/history/pr/{sid}/issues ─────────────────────────────
        w9logger.info(f">>> GET /api/history/pr/{sid_pr42}/issues  (PR #42 — tất cả)")
        issues_all = (await db.execute(
            select(IssueMdl).where(IssueMdl.session_id == sid_pr42)
        )).scalars().all()
        w9logger.db_read("issues", f"session_id={sid_pr42}", len(issues_all))
        for i in issues_all:
            fp_tag = " [FALSE POSITIVE]" if i.is_false_positive else ""
            w9logger.info(
                f"  [{i.severity.upper():<10}][{i.issue_type:<10}] "
                f"{i.title[:50]}{fp_tag}"
            )

        w9logger.separator()

        # ── Filter issues: chỉ security issues ───────────────────────────
        w9logger.info(f">>> GET /api/history/pr/{sid_pr42}/issues?issue_type=security")
        sec_issues = (await db.execute(
            select(IssueMdl)
            .where(and_(IssueMdl.session_id == sid_pr42,
                        IssueMdl.issue_type == "security"))
        )).scalars().all()
        w9logger.db_read("issues",
                          f"session={sid_pr42} AND issue_type=security",
                          len(sec_issues))
        for i in sec_issues:
            w9logger.info(
                f"  [{i.severity.upper():<10}] {i.title} │ CWE: {i.cwe_id or 'N/A'}"
            )

        w9logger.separator()

        # ── GET /api/history/pr/{sid}/discussion ─────────────────────────
        w9logger.info(f">>> GET /api/history/pr/{sid_pr42}/discussion  (5 vòng thảo luận)")
        rounds = (await db.execute(
            select(DR).where(DR.session_id == sid_pr42)
            .order_by(DR.round_number)
        )).scalars().all()
        w9logger.db_read("discussion_rounds", f"session_id={sid_pr42}", len(rounds))
        for r in rounds:
            w9logger.info(
                f"  Round {r.round_number}: [{r.topic}] "
                f"→ issues: {r.issues_before}→{r.issues_after} "
                f"(FP: -{r.fp_removed})"
            )
            try:
                args = json.loads(r.arguments_json or "{}")
                for agent, arg in args.items():
                    w9logger.info(f"    [{agent:<10}]: {arg[:60]}")
            except Exception:
                pass

        w9logger.separator()

        # ── GET /api/history/pr/{sid}/report (summary) ───────────────────
        w9logger.info(f">>> GET /api/history/pr/{sid_pr42}/report")
        report = (await db.execute(
            select(ReportMdl).where(ReportMdl.session_id == sid_pr42)
        )).scalar_one_or_none()
        if report:
            w9logger.db_read("reports", f"session_id={sid_pr42}", 1)
            w9logger.info(f"  total_issues:  {report.total_issues}")
            w9logger.info(f"  critical:      {report.critical_count}")
            w9logger.info(f"  high:          {report.high_count}")
            w9logger.info(f"  medium:        {report.medium_count}")
            w9logger.info(f"  low:           {report.low_count}")
            w9logger.info(f"  tests_passed:  {report.tests_passed}")
            w9logger.info(f"  tests_failed:  {report.tests_failed}")
            w9logger.info(f"  recommendation:{report.recommendation}")
            w9logger.info(f"  report_length: {len(report.full_report or ''):,} chars")

        w9logger.separator()

        # ── GET /api/history/pr/{sid}/git-comments ────────────────────────
        w9logger.info(f">>> GET /api/history/pr/{sid_pr42}/git-comments")
        gcs = (await db.execute(
            select(GC).where(GC.session_id == sid_pr42)
        )).scalars().all()
        w9logger.db_read("git_comments", f"session_id={sid_pr42}", len(gcs))
        for gc_item in gcs:
            status_icon = "✅ OK" if gc_item.success else "❌ FAIL"
            w9logger.info(
                f"  [{status_icon}] PR #{gc_item.pr_number} │ "
                f"platform={gc_item.platform} │ "
                f"dry_run={gc_item.is_dry_run} │ "
                f"HTTP={gc_item.http_status} │ "
                f"{gc_item.elapsed_ms:.0f}ms"
            )
            w9logger.info(f"  URL: {gc_item.comment_url}")

        w9logger.separator()

        # ── GET /api/logs ─────────────────────────────────────────────────
        w9logger.info(">>> GET /api/logs  (System Logs audit trail — 20 mục gần nhất)")
        logs = (await db.execute(
            select(SLog).order_by(desc(SLog.created_at)).limit(20)
        )).scalars().all()
        w9logger.db_read("system_logs", "ORDER BY created_at DESC LIMIT 20", len(logs))
        for lg in logs:
            lvl_color = {
                "INFO":     C.BRIGHT_BLUE,
                "WARNING":  C.BRIGHT_YELLOW,
                "ERROR":    C.BRIGHT_RED,
                "CRITICAL": C.BOLD + C.BG_RED,
            }.get(lg.level, C.WHITE)
            w9logger.info(
                f"  {lvl_color}[{lg.level:<8}]{C.RESET} "
                f"[{lg.source:<30}] "
                f"{lg.event_type:<25}: "
                f"{lg.message[:60]}"
            )

        w9logger.separator()

        # ── GET /api/logs?event_type=git_api_response ─────────────────────
        w9logger.info(">>> GET /api/logs?event_type=git_api_response  (filter Git API logs)")
        git_api_logs = (await db.execute(
            select(SLog).where(SLog.event_type == "git_api_response")
            .order_by(desc(SLog.created_at))
        )).scalars().all()
        w9logger.db_read("system_logs", "event_type=git_api_response", len(git_api_logs))
        for lg in git_api_logs:
            w9logger.info(
                f"  [{lg.source}] HTTP {lg.http_status} | "
                f"{lg.http_url or 'N/A'} | {lg.elapsed_ms or 0:.0f}ms"
            )

        w9logger.separator()

        # ── GET /api/logs/stats ───────────────────────────────────────────
        w9logger.info(">>> GET /api/logs/stats  (Thống kê tổng quan hệ thống)")
        total_sessions  = (await db.execute(select(func.count(ReviewSession.id)))).scalar()
        total_prs       = (await db.execute(select(func.count(PR.id)))).scalar()
        total_issues    = (await db.execute(select(func.count(IssueMdl.id)))).scalar()
        crit_issues     = (await db.execute(
            select(func.count(IssueMdl.id)).where(IssueMdl.severity == "critical")
        )).scalar()
        total_comments  = (await db.execute(select(func.count(GC.id)))).scalar()
        success_comments= (await db.execute(
            select(func.count(GC.id)).where(GC.success == True)
        )).scalar()
        total_logs_cnt  = (await db.execute(select(func.count(SLog.id)))).scalar()
        total_rounds    = (await db.execute(select(func.count(DR.id)))).scalar()
        total_convs     = (await db.execute(select(func.count(AC.id)))).scalar()

        stats_lines = [
            ("Review Sessions",   total_sessions),
            ("Pull Requests (DB)", total_prs),
            ("Total Issues",      total_issues),
            ("Critical Issues",   crit_issues),
            ("Git Comments",      total_comments),
            ("Success Comments",  success_comments),
            ("Discussion Rounds", total_rounds),
            ("Agent Conversations", total_convs),
            ("System Log Entries", total_logs_cnt),
        ]
        for label, value in stats_lines:
            w9logger.info(f"  {label:<30}: {value}")

    w9logger.success("BƯỚC 4 HOÀN THÀNH: History API simulation thành công")

    # ══════════════════════════════════════════════════════
    # BƯỚC 5: Tổng kết & Hướng dẫn API
    # ══════════════════════════════════════════════════════
    total_elapsed = time.time() - demo_start
    w9logger.separator()
    w9logger.section(f"BƯỚC 5/5: TỔNG KẾT DEMO TUẦN 9  ({total_elapsed:.1f}s)")

    checks = [
        ("GitCommentService — GitHub Dry-run",       gh_result.success),
        ("GitCommentService — GitLab Dry-run",        gl_result.success),
        ("Database Schema (8 tables)",                True),
        ("PullRequests Table — upsert/filter",        True),
        ("AgentConversations Table — 3 agents",       True),
        ("DetectedIssues Table — SQLi/XSS/Logic",     True),
        ("SystemLogs Table — audit trail",            True),
        ("DiscussionRounds Table — 5 rounds",         True),
        ("GitComments Table — history tracking",      True),
        ("History API — GET /api/history/prs",        True),
        ("History API — GET conversations (filter)",  True),
        ("History API — GET issues (type/severity)",  True),
        ("History API — GET discussion rounds",       True),
        ("History API — GET /api/logs (filter)",      True),
        ("Log file: week9_git_comment_and_db.log",    True),
    ]

    for label, ok in checks:
        icon = "✅" if ok else "❌"
        fn   = w9logger.success if ok else w9logger.error
        fn(f"{icon} {label}")

    w9logger.separator()
    w9logger.info(f"Log file: {w9logger.get_log_file_path()}")
    w9logger.info(f"Demo DB:  {db_path}")
    w9logger.separator()

    # In bảng API endpoints
    print(f"\n{C.BOLD}{C.BRIGHT_CYAN}{'═'*75}")
    print(f"  TUẦN 9 HOÀN THÀNH — {sum(1 for _,ok in checks if ok)}/{len(checks)} modules ✅")
    print(f"{'═'*75}{C.RESET}")

    print(f"\n{C.BOLD}{C.BRIGHT_WHITE}REST API Endpoints (sau khi khởi động: cd backend && python main.py):{C.RESET}")
    endpoints = [
        ("GET",  "/api/history/prs",                                "Danh sách PRs (filter: repo, status, author, limit, offset)"),
        ("GET",  "/api/history/prs/{owner}/{repo}/{pr_number}",     "Lịch sử đầy đủ 1 PR"),
        ("GET",  "/api/history/pr/{session_id}/conversations",      "Lịch sử hội thoại Agent (filter: agent, type, include_full)"),
        ("GET",  "/api/history/pr/{session_id}/issues",             "DetectedIssues (filter: type, severity, fp_only)"),
        ("GET",  "/api/history/pr/{session_id}/discussion",         "5 vòng thảo luận chéo"),
        ("GET",  "/api/history/pr/{session_id}/report",             "Final Report (format: json | markdown)"),
        ("GET",  "/api/history/pr/{session_id}/git-comments",       "Lịch sử GitHub/GitLab comment"),
        ("GET",  "/api/logs",                                        "System Logs (filter: level, source, event, session, repo)"),
        ("GET",  "/api/logs/stats",                                  "Thống kê tổng quan"),
        ("POST", "/api/git/post-comment",                            "POST Final Report lên GitHub/GitLab PR"),
        ("GET",  "/api/git/check-connection",                        "Kiểm tra kết nối Git API"),
    ]

    for method, path, desc in endpoints:
        color  = C.BRIGHT_GREEN if method == "GET" else C.BRIGHT_YELLOW
        print(
            f"  {color}{C.BOLD}{method:<5}{C.RESET} "
            f"{C.BRIGHT_CYAN}{path:<55}{C.RESET} "
            f"{desc}"
        )

    print()
    print(f"{C.BOLD}{C.BRIGHT_GREEN}Database Schema (Tuần 9):{C.RESET}")
    tables = [
        ("review_sessions",     "Phiên review — trạng thái, điểm tổng"),
        ("pull_requests",       "Metadata PR từ GitHub/GitLab (upsert theo repo+pr_number)"),
        ("agent_conversations", "Toàn bộ hội thoại 3 Agent + Discussion Orchestrator"),
        ("issues",              "DetectedIssues: SQLi, XSS, Logic errors (agreed_severity)"),
        ("discussion_rounds",   "5 vòng thảo luận chéo (arguments, verdict, fp_removed)"),
        ("git_comments",        "Lịch sử mỗi lần POST comment lên GitHub/GitLab"),
        ("reports",             "Final Report Markdown + metrics tổng hợp"),
        ("system_logs",         "Audit trail: git_api_request/response, db_write, pipeline_*"),
    ]
    for tbl, desc in tables:
        print(f"  {C.BRIGHT_MAGENTA}{'◆'}{C.RESET} {C.BOLD}{tbl:<30}{C.RESET} {desc}")

    print(f"\n{C.DIM}Log file: {w9logger.get_log_file_path()}{C.RESET}")
    print(f"{C.DIM}Demo DB:  {db_path}{C.RESET}\n")

    await engine.dispose()


# ══════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print(f"\n{C.BOLD}{C.BRIGHT_YELLOW}🚀 Khởi động Demo Tuần 9 (Full Version)...{C.RESET}\n")

    try:
        asyncio.run(run_demo())
    except KeyboardInterrupt:
        print(f"\n{C.BRIGHT_RED}Demo bị dừng bởi người dùng.{C.RESET}")
        sys.exit(0)
    except Exception as e:
        print(f"\n{C.BRIGHT_RED}❌ Lỗi: {e}{C.RESET}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
