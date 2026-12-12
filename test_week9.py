# -*- coding: utf-8 -*-
"""
test_week9.py — Kiểm thử End-to-End cho Tuần 9
================================================================================
Script này chạy hoàn toàn OFFLINE và tích hợp đầy đủ tất cả module Tuần 9:

  Module 1: GitHub/GitLab REST API Integration
    - GitCommentService: POST report lên PR comment
    - Dry-run mode (không cần token thật)
    - Mock/Live mode với logging đầy đủ

  Module 2: Database Schema + ORM (SQLite)
    - Bảng PullRequests     → lưu metadata PR từ GitHub/GitLab
    - Bảng AgentConversations → lưu toàn bộ lịch sử hội thoại 3 Agent
    - Bảng DetectedIssues   → chi tiết lỗi logic, SQLi, XSS
    - Bảng SystemLogs       → audit trail toàn bộ hệ thống

  Module 3: RESTful History API
    - GET /api/history/prs                         → Danh sách PRs (filter + pagination)
    - GET /api/history/pr/{id}/conversations       → Lịch sử hội thoại 3 Agent
    - GET /api/logs                                → System logs với filter

  Module 4: Logging (BẮTBUỘC)
    - Log mọi request/response GitHub/GitLab API
    - Log mọi DB write/read operation
    - Output cả file + terminal (màu ANSI)
    - File: logs/week9_git_comment_and_db.log

Cách chạy:
    python -X utf8 test_week9.py
    python -X utf8 test_week9.py --live-token ghp_xxxx   # dùng token thật
"""
import asyncio
import sys
import os
import json
import io
import time
import argparse

# ── Fix UTF-8 output trên Windows ──────────────────────────────────────────
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    os.environ["PYTHONUTF8"] = "1"

# ── Cài đặt paths ──────────────────────────────────────────────────────────
ROOT    = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(ROOT, "backend")
sys.path.insert(0, BACKEND)
sys.path.insert(0, ROOT)

# ── Nhập logger (phải import sớm để ghi log ngay từ đầu) ───────────────────
from backend.core.week9_logger import w9logger, C


# ══════════════════════════════════════════════════════════════════════════
#  DỮ LIỆU MẪU — Mô phỏng kết quả từ pipeline Tuần 8
# ══════════════════════════════════════════════════════════════════════════

PR_MOCK = {
    "pr_number":     42,
    "pr_title":      "feat: Thêm hệ thống xác thực người dùng",
    "pr_url":        "https://github.com/example/myapp/pull/42",
    "repo_name":     "example/myapp",
    "author":        "dev_nguyen",
    "base_branch":   "main",
    "head_branch":   "feature/user-auth",
    "pr_status":     "open",
    "pr_body":       "Thêm login, register, JWT auth. Fixes #38.",
    "labels":        "feature,auth,security",
    "additions":     265,
    "deletions":     18,
    "changed_files": 6,
    "platform":      "github",
}

# Mô phỏng kết quả Agent 1 - Code Reviewer
REVIEWER_RESULT = {
    "prompt_summary": "Phân tích code diff của PR #42: feat: Thêm hệ thống xác thực người dùng",
    "code_quality_score": 35,
    "summary": "PR có nhiều vấn đề nghiêm trọng cần sửa trước khi merge",
    "issues": [
        {
            "issue_type": "logic",
            "severity":   "critical",
            "title":      "Division by Zero trong calculate_discount()",
            "description":"Hàm không kiểm tra quantity <= 0 trước khi chia",
            "file_path":  "src/utils/calculator.py",
            "line_number": 47,
            "code_snippet": "def calculate_discount(price, quantity):\n    return price / quantity  # BUG: quantity có thể = 0",
            "suggestion":  "Thêm `if quantity <= 0: raise ValueError('...')`",
            "confidence":  0.98,
        },
        {
            "issue_type": "logic",
            "severity":   "high",
            "title":      "Hardcoded Secret Key trong config.py",
            "description":"SECRET_KEY = 'my_super_secret_123' không nên hardcode",
            "file_path":  "config.py",
            "line_number": 12,
            "code_snippet": "SECRET_KEY = 'my_super_secret_123'",
            "suggestion":  "Dùng os.environ.get('SECRET_KEY') và .env file",
            "confidence":  0.99,
        },
        {
            "issue_type": "logic",
            "severity":   "medium",
            "title":      "Thiếu Input Validation cho tuổi người dùng",
            "description":"Không validate age > 0 và age < 150",
            "file_path":  "src/models/user.py",
            "line_number": 83,
            "code_snippet": "user.age = request.age  # Không validate",
            "suggestion":  "Dùng Pydantic validator hoặc kiểm tra thủ công",
            "confidence":  0.87,
        },
    ],
    "positive_notes": ["Cấu trúc code rõ ràng", "Có docstring tốt"],
}

# Mô phỏng kết quả Agent 2 - Security Specialist
SECURITY_RESULT = {
    "prompt_summary": "Quét bảo mật PR #42 với context từ Agent 1 (Reviewer)",
    "security_score": 20,
    "risk_level":     "critical",
    "vulnerabilities": [
        {
            "issue_type":      "security",
            "severity":        "critical",
            "title":           "SQL Injection trong login_user()",
            "description":     "Câu query nối chuỗi trực tiếp với input user: `SELECT * FROM users WHERE username='"+"{username}'"+"` — kẻ tấn công có thể inject `' OR 1=1--`",
            "file_path":       "src/auth/login.py",
            "line_number":     34,
            "code_snippet":    "query = f\"SELECT * FROM users WHERE username='{username}' AND password='{password}'\"",
            "fix_recommendation": "Dùng parameterized queries: cursor.execute('SELECT...WHERE username=?', (username,))",
            "cwe_id":          "CWE-89",
            "owasp_category":  "A03:2021 – Injection",
            "confidence":      0.99,
        },
        {
            "issue_type":      "security",
            "severity":        "high",
            "title":           "Cross-Site Scripting (XSS) trong profile.html",
            "description":     "Dữ liệu user không được escape: `{{ user.bio | safe }}` cho phép inject script độc hại",
            "file_path":       "templates/profile.html",
            "line_number":     28,
            "code_snippet":    '<p>{{ user.bio | safe }}</p>  {# XSS vulnerability #}',
            "fix_recommendation": "Bỏ filter `| safe`, dùng auto-escaping mặc định của Jinja2",
            "cwe_id":          "CWE-79",
            "owasp_category":  "A03:2021 – Injection",
            "confidence":      0.97,
        },
        {
            "issue_type":      "security",
            "severity":        "critical",
            "title":           "Mật khẩu lưu dạng Plaintext",
            "description":     "users.password lưu plaintext trong DB, không hash",
            "file_path":       "src/auth/register.py",
            "line_number":     21,
            "code_snippet":    "db.users.insert({'username': username, 'password': password})",
            "fix_recommendation": "Dùng bcrypt hoặc argon2: `hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())`",
            "cwe_id":          "CWE-256",
            "owasp_category":  "A02:2021 – Cryptographic Failures",
            "confidence":      0.99,
        },
        {
            "issue_type":      "security",
            "severity":        "high",
            "title":           "CSRF Vulnerability — Thiếu CSRF Token",
            "description":     "Form POST không có CSRF protection, dễ bị tấn công Cross-Site Request Forgery",
            "file_path":       "templates/login.html",
            "line_number":     15,
            "code_snippet":    '<form action="/login" method="POST">  {# No CSRF token #}',
            "fix_recommendation": "Thêm `{{ csrf_token() }}` vào form và dùng Flask-WTF/Django CSRF middleware",
            "cwe_id":          "CWE-352",
            "owasp_category":  "A01:2021 – Broken Access Control",
            "confidence":      0.93,
        },
    ],
}

# Mô phỏng kết quả Agent 3 - QA Agent
QA_RESULT = {
    "prompt_summary": "Sinh và chạy Unit Test cho PR #42",
    "tests_passed":    18,
    "tests_failed":    1,
    "test_coverage":   72.4,
    "test_results": [
        {"test_name": "test_register_valid_user",     "status": "passed", "execution_time": 0.12},
        {"test_name": "test_register_duplicate",      "status": "passed", "execution_time": 0.08},
        {"test_name": "test_login_correct",           "status": "passed", "execution_time": 0.11},
        {"test_name": "test_login_wrong_password",    "status": "passed", "execution_time": 0.09},
        {"test_name": "test_calculate_discount_normal","status": "passed", "execution_time": 0.05},
        {"test_name": "test_calculate_discount_zero", "status": "failed",
         "execution_time": 0.03, "error_message": "ZeroDivisionError: division by zero"},
    ],
}

# Mô phỏng 5 vòng thảo luận chéo (từ Tuần 8)
DISCUSSION_ROUNDS_MOCK = [
    {
        "round_number": 1,
        "topic":        "Introduction & Initial Findings",
        "participants": ["reviewer", "security", "qa"],
        "arguments": {
            "reviewer": "Tôi phát hiện 3 lỗi logic: Division by Zero, Hardcoded Secret, Missing Validation.",
            "security": "Tôi phát hiện 4 lỗ hổng nghiêm trọng: SQL Injection, XSS, Plaintext Password, CSRF.",
            "qa":       "18/19 tests passed. Sandbox xác nhận Division by Zero raise exception.",
        },
        "verdict":   "Mỗi agent đã trình bày findings. Tổng: 7 issues cần đánh giá.",
        "reasoning": "Vòng 1: Tổng hợp báo cáo đầu vào từ 3 agent.",
        "issues_before": 7,
        "issues_after":  7,
        "fp_removed":    0,
    },
    {
        "round_number": 2,
        "topic":        "Cross-Agent Validation",
        "participants": ["reviewer", "security", "qa"],
        "arguments": {
            "reviewer": "Xác nhận SQL Injection và XSS có backing từ code quality analysis — hardcoded secret làm trầm trọng hơn.",
            "security": "Issues logic của Reviewer dẫn đến lỗ hổng bảo mật cascade. Division by Zero có thể gây DoS.",
            "qa":       "Test failures xác nhận lỗi logic thực tế. test_calculate_discount_zero FAILED.",
        },
        "verdict":   "Cross-validation hoàn tất. 0/7 issues là duplicate.",
        "reasoning": "Đối chiếu findings giữa 3 agent — mỗi issue có root cause độc lập.",
        "issues_before": 7,
        "issues_after":  7,
        "fp_removed":    0,
    },
    {
        "round_number": 3,
        "topic":        "Sandbox Execution Integration",
        "participants": ["reviewer", "security", "qa"],
        "arguments": {
            "reviewer": "Sandbox xác nhận Division by Zero. Hardcoded secret không fail test nhưng là lỗi thiết kế.",
            "security": "SQL Injection payload `' OR '1'='1` thành công trong sandbox → confirmed CRITICAL.",
            "qa":       "3 test suites: 18 passed, 1 failed (TestCalculator). Coverage 72.4%.",
        },
        "verdict":   "Sandbox chạy 3 suites: 18 passed, 1 failed. Runtime evidence tích hợp vào 4/7 issues.",
        "reasoning": "Kết hợp runtime evidence vào issues: SQLi và Division by Zero được runtime-confirmed.",
        "issues_before": 7,
        "issues_after":  7,
        "fp_removed":    0,
    },
    {
        "round_number": 4,
        "topic":        "False Positive Elimination",
        "participants": ["reviewer", "security", "qa"],
        "arguments": {
            "reviewer": "Đồng ý loại 0 FP — tất cả issues đều có evidence rõ ràng từ code.",
            "security": "Mỗi security issue đều được xác nhận bằng code snippet cụ thể.",
            "qa":       "Test failures không contradict bất kỳ confirmed issue nào.",
        },
        "verdict":   "Loại bỏ 0 false positives. Còn lại 7 issues đã xác nhận.",
        "reasoning": "Áp dụng 3 quy tắc lọc FP: (1) code evidence, (2) runtime evidence, (3) test evidence.",
        "issues_before": 7,
        "issues_after":  7,
        "fp_removed":    0,
    },
    {
        "round_number": 5,
        "topic":        "Severity Consensus",
        "participants": ["reviewer", "security", "qa"],
        "arguments": {
            "reviewer": "Critical nếu gây data loss. SQL Injection → Critical. Hardcoded Secret → High (đã có).",
            "security": "SQL Injection và Plaintext Password → Critical (CWE-89, CWE-256). XSS → High. CSRF → High.",
            "qa":       "Test failures hỗ trợ severity: Division by Zero = Critical khi ảnh hưởng production.",
        },
        "verdict":   "Distribution cuối: critical=3, high=3, medium=1.",
        "reasoning": "Điều chỉnh severity theo consensus 3 agent: SQLi, Plaintext, Division by Zero → Critical.",
        "issues_before": 7,
        "issues_after":  7,
        "fp_removed":    0,
    },
]

# Pipeline result tổng hợp (mô phỏng output từ Tuần 8)
PIPELINE_RESULT_MOCK = {
    "reviewer":  REVIEWER_RESULT,
    "security":  SECURITY_RESULT,
    "qa":        QA_RESULT,
    "discussion": {
        "rounds": DISCUSSION_ROUNDS_MOCK,
        "confirmed_issues": [
            {"title": "SQL Injection trong login_user()",     "agreed_severity": "critical"},
            {"title": "Mật khẩu lưu dạng Plaintext",         "agreed_severity": "critical"},
            {"title": "Division by Zero trong calculate_discount()", "agreed_severity": "critical"},
            {"title": "Cross-Site Scripting (XSS) trong profile.html", "agreed_severity": "high"},
            {"title": "CSRF Vulnerability — Thiếu CSRF Token", "agreed_severity": "high"},
            {"title": "Hardcoded Secret Key trong config.py",  "agreed_severity": "high"},
            {"title": "Thiếu Input Validation cho tuổi người dùng", "agreed_severity": "medium"},
        ],
        "false_positives_removed": 0,
        "final_issue_count":       7,
    },
    "pipeline_success": True,
}

# Final Report Markdown (từ FinalReportGenerator Tuần 8)
FINAL_REPORT_MARKDOWN = """# 🤖 DevSecOps Multi-Agent Security Report

> **Pull Request #42**: feat: Thêm hệ thống xác thực người dùng
> **Author**: `dev_nguyen` | **Repository**: `example/myapp`
> **Overall Risk**: 🔴 **CRITICAL** | **Score**: 18/100
> **Analyzed**: {timestamp}

---

## 📊 Kết quả Tổng hợp (Sau 5 vòng Thảo luận Chéo)

| Chỉ số | Giá trị |
|--------|---------|
| Issues xác nhận | **7** (3 Critical, 3 High, 1 Medium) |
| False Positives loại bỏ | **0** (0.0%) |
| Sandbox Tests | 18 passed / 1 failed |
| Test Coverage | 72.4% |
| Code Quality Score | **35/100** |
| Security Score | **20/100** |
| Overall Score (sau thảo luận) | **18/100** |

## ⚠️ Khuyến nghị: **REQUEST CHANGES** — Yêu cầu sửa lỗi trước khi merge

---

## 🔴 Critical Issues (3)

### 1. SQL Injection trong `login_user()`
- **File**: `src/auth/login.py:34` | **CWE**: CWE-89 | **OWASP**: A03:2021
- **Mô tả**: Câu query nối chuỗi trực tiếp với input user → kẻ tấn công có thể inject `' OR 1=1--`
- **Code lỗi**:
```python
query = f"SELECT * FROM users WHERE username='{username}' AND password='{password}'"
```
- **Fix**: Dùng parameterized queries
```python
cursor.execute("SELECT * FROM users WHERE username=? AND password=?", (username, hashed_pw))
```
- ✅ **Sandbox confirmed**: Payload `' OR '1'='1` bypass authentication thành công

### 2. Mật khẩu lưu dạng Plaintext
- **File**: `src/auth/register.py:21` | **CWE**: CWE-256 | **OWASP**: A02:2021
- **Mô tả**: Password không được hash trước khi lưu DB → data breach → lộ toàn bộ mật khẩu
- **Fix**: Dùng bcrypt/argon2
```python
import bcrypt
hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
```

### 3. Division by Zero trong `calculate_discount()`
- **File**: `src/utils/calculator.py:47` | **Tất cả 3 Agent đồng thuận**: CRITICAL
- **Mô tả**: Không kiểm tra `quantity <= 0` → `ZeroDivisionError` crash production
- ✅ **Test confirmed**: `test_calculate_discount_zero` FAILED với `ZeroDivisionError`

---

## 🟠 High Issues (3)

### 4. Cross-Site Scripting (XSS)
- **File**: `templates/profile.html:28` | **CWE**: CWE-79
- **Code lỗi**: `{{ user.bio | safe }}` — Bỏ filter `| safe`

### 5. CSRF Vulnerability
- **File**: `templates/login.html:15` | **CWE**: CWE-352
- **Fix**: Thêm CSRF token vào form

### 6. Hardcoded Secret Key
- **File**: `config.py:12`
- **Fix**: `os.environ.get('SECRET_KEY')` + file `.env`

---

## 🟡 Medium Issues (1)

### 7. Thiếu Input Validation
- **File**: `src/models/user.py:83`
- **Fix**: Thêm validation `age > 0 and age < 150`

---

## 🧪 Kết quả Unit Test (Agent 3 - QA)
- ✅ **18 tests passed** | ❌ **1 test failed**
- `test_calculate_discount_zero`: ZeroDivisionError

---

## 📋 5 Vòng Thảo luận Chéo Agent

| Vòng | Chủ đề | Kết quả |
|------|--------|---------|
| 1 | Introduction & Initial Findings | Tổng hợp: 7 issues |
| 2 | Cross-Agent Validation | 0 duplicate findings |
| 3 | Sandbox Execution | SQLi runtime-confirmed |
| 4 | False Positive Elimination | 0 FP loại bỏ |
| 5 | Severity Consensus | Critical=3, High=3, Medium=1 |

---

*🤖 Báo cáo tự động bởi DevSecOps Multi-Agent System — Tuần 9*
*🗓️ Generated: {timestamp}*
""".replace("{timestamp}", time.strftime("%Y-%m-%d %H:%M UTC"))


# ══════════════════════════════════════════════════════════════════════════
#  DATABASE SETUP
# ══════════════════════════════════════════════════════════════════════════
async def setup_test_database():
    """Khởi tạo SQLite database riêng cho test Week 9."""
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
    from backend.database.models import Base

    db_path = os.path.join(ROOT, "test_week9.db")
    # Xóa file cũ để test sạch
    if os.path.exists(db_path):
        os.remove(db_path)
        w9logger.info(f"  Đã xóa DB cũ: {db_path}")

    db_url = f"sqlite+aiosqlite:///{db_path}"
    engine = create_async_engine(db_url, echo=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    w9logger.success(f"  Database mới tạo tại: {db_path}")

    SessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    return engine, SessionLocal, db_path


# ══════════════════════════════════════════════════════════════════════════
#  TEST SUITE CHÍNH
# ══════════════════════════════════════════════════════════════════════════
async def run_week9_test_suite(github_token: str = None):
    """
    Chạy toàn bộ test suite Tuần 9 với logging đầy đủ.

    Args:
        github_token: GitHub PAT token. None → dry-run/mock mode.
    """
    PIPELINE_RESULT_MOCK["final_report"] = FINAL_REPORT_MARKDOWN

    # ─── Banner ───────────────────────────────────────────────────────────
    banner = f"""
{C.BOLD}{C.BRIGHT_CYAN}
╔══════════════════════════════════════════════════════════════════════╗
║        DevSecOps Multi-Agent System — TUẦN 9 TEST SUITE            ║
║  Module 1: GitHub/GitLab API  |  Module 2: Database ORM            ║
║  Module 3: History REST API   |  Module 4: Mandatory Logging       ║
╚══════════════════════════════════════════════════════════════════════╝
{C.RESET}"""
    print(banner)

    w9logger.section("KHỞI ĐỘNG TEST TUẦN 9")
    w9logger.info(f"  Log file:      {w9logger.get_log_file_path()}")
    w9logger.info(f"  PR:            #{PR_MOCK['pr_number']} | {PR_MOCK['repo_name']}")
    w9logger.info(f"  GitHub Token:  {'✅ CÓ (LIVE mode)' if github_token else '⚠️  KHÔNG CÓ (Dry-run/Mock mode)'}")
    w9logger.info(f"  Thời gian:     {time.strftime('%Y-%m-%d %H:%M:%S')}")
    w9logger.separator()

    test_start = time.time()
    results    = {}

    # ════════════════════════════════════════════════════════════════════
    #  TEST 1: Khởi tạo Database + Schema
    # ════════════════════════════════════════════════════════════════════
    w9logger.section("TEST 1/5: DATABASE SCHEMA & ORM SETUP")
    w9logger.info("Module 2: Thiết kế Schema và cấu hình ORM (SQLite)")
    w9logger.info("Bảng: PullRequests | AgentConversations | DetectedIssues | SystemLogs")
    w9logger.separator()

    t1 = time.time()
    try:
        engine, SessionLocal, db_path = await setup_test_database()

        # In ra schema description
        w9logger.info("Schema Overview:")
        tables = [
            ("pull_requests",       "Metadata PR: số PR, title, author, platform, status"),
            ("review_sessions",     "Mỗi lần review: score, status, created_at"),
            ("agent_conversations", "Lịch sử hội thoại đầy đủ 3 Agent (ai_dialog + discussion)"),
            ("issues",              "DetectedIssues: logic, SQLi/XSS, severity, CWE, OWASP"),
            ("discussion_rounds",   "5 vòng thảo luận chéo: topic, arguments, verdict"),
            ("git_comments",        "Lịch sử comment đã POST lên GitHub/GitLab"),
            ("system_logs",         "Audit trail: git_api_request/response, db_write/read"),
            ("reports",             "Final Report Markdown + điểm số tổng hợp"),
        ]
        for tbl, desc in tables:
            w9logger.info(f"  📋 {tbl:<26} → {desc}")

        results["test1_db_setup"] = {"status": "PASS", "elapsed": time.time() - t1}
        w9logger.success(f"TEST 1 PASS: Database sẵn sàng tại {db_path}")

    except Exception as e:
        results["test1_db_setup"] = {"status": "FAIL", "error": str(e)}
        w9logger.error(f"TEST 1 FAIL: {e}")
        raise

    # ════════════════════════════════════════════════════════════════════
    #  TEST 2: Insert dữ liệu mẫu vào tất cả bảng
    # ════════════════════════════════════════════════════════════════════
    w9logger.separator()
    w9logger.section("TEST 2/5: DATABASE INSERT — PullRequests, Issues, Conversations")
    w9logger.info("Module 2: ORM CRUD operations với đầy đủ logging")
    w9logger.separator()

    t2 = time.time()
    session_id = None
    try:
        from backend.database.models import (
            ReviewSession, Report, PullRequest, SystemLog,
            DiscussionRound, AgentConversation, GitComment, Issue, TestResult
        )
        from sqlalchemy import select

        async with SessionLocal() as db:
            # ── INSERT ReviewSession ──────────────────────────────────
            w9logger.info("INSERT → review_sessions")
            session = ReviewSession(
                pr_number    = PR_MOCK["pr_number"],
                pr_title     = PR_MOCK["pr_title"],
                pr_url       = PR_MOCK["pr_url"],
                repo_name    = PR_MOCK["repo_name"],
                author       = PR_MOCK["author"],
                status       = "completed",
                overall_score= 18.0,
            )
            db.add(session)
            await db.commit()
            await db.refresh(session)
            session_id = session.id
            w9logger.db_write("review_sessions", "INSERT", session_id,
                              f"PR #{PR_MOCK['pr_number']} [{PR_MOCK['repo_name']}]")

            # ── INSERT PullRequest (Bảng mới Tuần 9) ─────────────────
            w9logger.info("INSERT → pull_requests [TUẦN 9 - Bảng mới]")
            pr_record = PullRequest(
                pr_number     = PR_MOCK["pr_number"],
                pr_title      = PR_MOCK["pr_title"],
                pr_url        = PR_MOCK["pr_url"],
                repo_name     = PR_MOCK["repo_name"],
                author        = PR_MOCK["author"],
                base_branch   = PR_MOCK["base_branch"],
                head_branch   = PR_MOCK["head_branch"],
                pr_status     = PR_MOCK["pr_status"],
                pr_body       = PR_MOCK["pr_body"],
                labels        = PR_MOCK["labels"],
                additions     = PR_MOCK["additions"],
                deletions     = PR_MOCK["deletions"],
                changed_files = PR_MOCK["changed_files"],
                platform      = PR_MOCK["platform"],
                review_count  = 1,
            )
            db.add(pr_record)
            await db.commit()
            await db.refresh(pr_record)
            w9logger.db_write("pull_requests", "INSERT", pr_record.id,
                              f"PR #{pr_record.pr_number} [{pr_record.repo_name}] "
                              f"platform={pr_record.platform}")

            # ── INSERT Issues (DetectedIssues) ────────────────────────
            w9logger.info("INSERT → issues [DetectedIssues: logic + SQLi/XSS]")
            all_issues_data = []
            for issue in REVIEWER_RESULT["issues"]:
                all_issues_data.append(Issue(
                    session_id   = session_id,
                    issue_type   = "logic",
                    severity     = issue["severity"],
                    title        = issue["title"],
                    description  = issue["description"],
                    file_path    = issue["file_path"],
                    line_number  = issue["line_number"],
                    code_snippet = issue["code_snippet"],
                    suggestion   = issue["suggestion"],
                    source_agents= "reviewer",
                    confidence   = issue["confidence"],
                ))

            for vuln in SECURITY_RESULT["vulnerabilities"]:
                agreed = next(
                    (c["agreed_severity"] for c in PIPELINE_RESULT_MOCK["discussion"]["confirmed_issues"]
                     if c["title"] == vuln["title"]),
                    vuln["severity"]
                )
                all_issues_data.append(Issue(
                    session_id     = session_id,
                    issue_type     = "security",
                    severity       = vuln["severity"],
                    agreed_severity= agreed,
                    title          = vuln["title"],
                    description    = vuln["description"],
                    file_path      = vuln["file_path"],
                    line_number    = vuln["line_number"],
                    code_snippet   = vuln["code_snippet"],
                    suggestion     = vuln["fix_recommendation"],
                    cwe_id         = vuln["cwe_id"],
                    owasp_category = vuln["owasp_category"],
                    source_agents  = "security",
                    confidence     = vuln["confidence"],
                ))

            db.add_all(all_issues_data)
            await db.commit()
            w9logger.db_write("issues", "BULK INSERT", None,
                              f"{len(all_issues_data)} issues (3 logic + 4 security) cho session {session_id}")

            # ── INSERT AgentConversations ──────────────────────────────
            w9logger.info("INSERT → agent_conversations [Lịch sử hội thoại 3 Agent]")
            conv_records = []
            for agent_name, result in [("reviewer", REVIEWER_RESULT),
                                        ("security", SECURITY_RESULT),
                                        ("qa",       QA_RESULT)]:
                # User prompt
                conv_records.append(AgentConversation(
                    session_id        = session_id,
                    agent_name        = agent_name,
                    role              = "user",
                    content           = result["prompt_summary"],
                    conversation_type = "ai_dialog",
                    token_count       = len(result["prompt_summary"].split()),
                ))
                # Assistant response
                resp_content = json.dumps(
                    {k: v for k, v in result.items() if k not in ["prompt_summary"]},
                    ensure_ascii=False, indent=2
                )[:3000]
                conv_records.append(AgentConversation(
                    session_id        = session_id,
                    agent_name        = agent_name,
                    role              = "assistant",
                    content           = resp_content,
                    conversation_type = "ai_dialog",
                    token_count       = len(resp_content.split()),
                ))

            # Discussion round conversations
            for rnd in DISCUSSION_ROUNDS_MOCK:
                for agent, argument in rnd["arguments"].items():
                    conv_type = {
                        1: "discussion_intro",
                        2: "cross_validation",
                        3: "sandbox_integration",
                        4: "fp_elimination",
                        5: "severity_consensus",
                    }.get(rnd["round_number"], "ai_dialog")
                    conv_records.append(AgentConversation(
                        session_id        = session_id,
                        agent_name        = agent,
                        role              = "argument",
                        content           = argument,
                        conversation_type = conv_type,
                        round_number      = rnd["round_number"],
                    ))

            db.add_all(conv_records)
            await db.commit()
            w9logger.db_write("agent_conversations", "BULK INSERT", None,
                              f"{len(conv_records)} messages (6 ai_dialog + 15 discussion) cho session {session_id}")

            # ── INSERT DiscussionRounds ────────────────────────────────
            w9logger.info("INSERT → discussion_rounds [5 vòng thảo luận chéo]")
            for rnd in DISCUSSION_ROUNDS_MOCK:
                dr = DiscussionRound(
                    session_id    = session_id,
                    round_number  = rnd["round_number"],
                    topic         = rnd["topic"],
                    participants  = ",".join(rnd["participants"]),
                    arguments_json= json.dumps(rnd["arguments"], ensure_ascii=False),
                    verdict       = rnd["verdict"],
                    reasoning     = rnd["reasoning"],
                    issues_before = rnd["issues_before"],
                    issues_after  = rnd["issues_after"],
                    fp_removed    = rnd["fp_removed"],
                )
                db.add(dr)
            await db.commit()
            w9logger.db_write("discussion_rounds", "BULK INSERT", None,
                              f"5 rounds cho session {session_id}")

            # ── INSERT TestResults ─────────────────────────────────────
            w9logger.info("INSERT → test_results [QA Agent unit tests]")
            from backend.database.models import TestResult
            for tr in QA_RESULT["test_results"]:
                db.add(TestResult(
                    session_id     = session_id,
                    test_name      = tr["test_name"],
                    status         = tr["status"],
                    execution_time = tr.get("execution_time", 0),
                    error_message  = tr.get("error_message"),
                ))
            await db.commit()
            w9logger.db_write("test_results", "BULK INSERT", None,
                              f"{len(QA_RESULT['test_results'])} tests cho session {session_id}")

            # ── INSERT Report ──────────────────────────────────────────
            w9logger.info("INSERT → reports [Final Report Markdown]")
            report = Report(
                session_id    = session_id,
                summary       = "PR #42: 7 issues (3 Critical). Score 18/100. REQUEST CHANGES.",
                full_report   = FINAL_REPORT_MARKDOWN,
                total_issues  = 7,
                critical_count= 3,
                high_count    = 3,
                medium_count  = 1,
                low_count     = 0,
                tests_passed  = 18,
                tests_failed  = 1,
                recommendation= "REQUEST_CHANGES",
                overall_score_after_discussion = 18.0,
                false_positive_count           = 0,
                sandbox_pass_count             = 18,
                sandbox_fail_count             = 1,
            )
            db.add(report)
            await db.commit()
            w9logger.db_write("reports", "INSERT", None, f"session_id={session_id}")

            # ── INSERT SystemLogs ──────────────────────────────────────
            w9logger.info("INSERT → system_logs [Audit trail pipeline]")
            pipeline_logs = [
                ("INFO", "orchestrator",           "pipeline_start",       f"Pipeline bắt đầu cho PR #{PR_MOCK['pr_number']}"),
                ("INFO", "reviewer_agent",          "agent_run",            f"Agent 1 (Reviewer) hoàn thành: 3 issues, score=35"),
                ("INFO", "security_agent",          "agent_run",            f"Agent 2 (Security) hoàn thành: 4 vulns, score=20"),
                ("INFO", "qa_agent",                "agent_run",            f"Agent 3 (QA) hoàn thành: 18 passed, 1 failed"),
                ("INFO", "sandbox_runner",          "sandbox_run",          f"Sandbox: 3 suites, 18 passed, 1 failed, coverage=72.4%"),
                ("INFO", "discussion_orchestrator", "discussion_complete",   "5 rounds hoàn thành. Confirmed: 7 issues, FP: 0"),
                ("INFO", "final_report_generator",  "report_generated",     f"Final Report: {len(FINAL_REPORT_MARKDOWN):,} chars"),
            ]
            for level, source, event_type, message in pipeline_logs:
                db.add(SystemLog(
                    level=level, source=source, event_type=event_type,
                    message=message, session_id=session_id,
                    pr_number=PR_MOCK["pr_number"], repo_name=PR_MOCK["repo_name"],
                ))
            await db.commit()
            w9logger.db_write("system_logs", "BULK INSERT", None,
                              f"{len(pipeline_logs)} pipeline log entries")

        results["test2_db_insert"] = {
            "status":        "PASS",
            "session_id":    session_id,
            "pr_db_id":      pr_record.id,
            "issues_saved":  len(all_issues_data),
            "convs_saved":   len(conv_records),
            "rounds_saved":  5,
            "elapsed":       time.time() - t2,
        }
        w9logger.success(
            f"TEST 2 PASS: Đã insert đầy đủ dữ liệu | "
            f"session_id={session_id} | "
            f"{len(all_issues_data)} issues | "
            f"{len(conv_records)} conversations | 5 discussion rounds"
        )

    except Exception as e:
        results["test2_db_insert"] = {"status": "FAIL", "error": str(e)}
        w9logger.error(f"TEST 2 FAIL: {e}")
        import traceback; traceback.print_exc()
        raise

    # Lưu Report vào namespace để dùng ở các bước sau
    from backend.database.models import Report

    # ════════════════════════════════════════════════════════════════════
    #  TEST 3: GitHub/GitLab API — Post Comment
    # ════════════════════════════════════════════════════════════════════
    w9logger.separator()
    w9logger.section("TEST 3/5: GITHUB/GITLAB API — POST PR COMMENT")
    w9logger.info("Module 1: Tích hợp GitHub/GitLab REST API")
    w9logger.info(f"  Mode: {'LIVE (token thật)' if github_token else 'DRY-RUN/MOCK (không token)'}")
    w9logger.separator()

    t3 = time.time()
    try:
        from backend.core.git_comment_service import GitCommentService

        service = GitCommentService(
            platform = PR_MOCK["platform"],
            token    = github_token,
            repo     = PR_MOCK["repo_name"],
            dry_run  = not github_token,
        )

        # Check connection
        w9logger.info("Kiểm tra kết nối API...")
        conn_info = await service.check_connection()
        w9logger.info(f"  Connection: {json.dumps(conn_info, ensure_ascii=False)}")

        # POST Final Report lên PR Comment
        w9logger.info(f"POST Final Report lên PR #{PR_MOCK['pr_number']}...")
        w9logger.info(f"  Report length: {len(FINAL_REPORT_MARKDOWN):,} ký tự")

        comment_result = await service.post_report(
            pr_number       = PR_MOCK["pr_number"],
            report_markdown = FINAL_REPORT_MARKDOWN,
            pr_title        = PR_MOCK["pr_title"],
        )

        # Log chi tiết kết quả
        w9logger.info("Kết quả POST comment:")
        w9logger.info(f"  success:          {comment_result.success}")
        w9logger.info(f"  platform:         {comment_result.platform}")
        w9logger.info(f"  comment_id:       {comment_result.comment_id}")
        w9logger.info(f"  comment_url:      {comment_result.comment_url}")
        w9logger.info(f"  http_status:      {comment_result.http_status}")
        w9logger.info(f"  is_dry_run:       {comment_result.is_dry_run}")
        w9logger.info(f"  truncated:        {comment_result.truncated}")
        w9logger.info(f"  original_length:  {comment_result.original_length:,}")
        w9logger.info(f"  posted_length:    {comment_result.posted_length:,}")
        w9logger.info(f"  elapsed_ms:       {comment_result.elapsed_ms:.1f}ms")

        # Lưu vào database
        async with SessionLocal() as db:
            gc = GitComment(
                session_id      = session_id,
                pr_number       = PR_MOCK["pr_number"],
                repo_name       = PR_MOCK["repo_name"],
                platform        = comment_result.platform,
                comment_id      = str(comment_result.comment_id) if comment_result.comment_id else None,
                comment_url     = comment_result.comment_url,
                is_dry_run      = comment_result.is_dry_run,
                success         = comment_result.success,
                http_status     = comment_result.http_status,
                body_length     = comment_result.posted_length,
                original_length = comment_result.original_length,
                truncated       = comment_result.truncated,
                elapsed_ms      = comment_result.elapsed_ms,
            )
            db.add(gc)

            # Log API call vào SystemLog
            db.add(SystemLog(
                level       = "INFO" if comment_result.success else "ERROR",
                source      = "git_comment_service",
                event_type  = "git_api_response",
                message     = (f"POST comment {'OK' if comment_result.success else 'FAILED'} "
                               f"| HTTP {comment_result.http_status} "
                               f"| {'[DRY-RUN]' if comment_result.is_dry_run else '[LIVE]'} "
                               f"| elapsed={comment_result.elapsed_ms:.1f}ms"),
                details     = json.dumps({
                    "success":     comment_result.success,
                    "comment_url": comment_result.comment_url,
                    "elapsed_ms":  comment_result.elapsed_ms,
                    "dry_run":     comment_result.is_dry_run,
                    "truncated":   comment_result.truncated,
                }, ensure_ascii=False),
                session_id  = session_id,
                pr_number   = PR_MOCK["pr_number"],
                repo_name   = PR_MOCK["repo_name"],
                http_method = "POST",
                http_url    = f"https://api.github.com/repos/{PR_MOCK['repo_name']}/issues/{PR_MOCK['pr_number']}/comments",
                http_status = comment_result.http_status,
                elapsed_ms  = comment_result.elapsed_ms,
            ))

            await db.commit()
            w9logger.db_write("git_comments", "INSERT", gc.id,
                              f"PR #{PR_MOCK['pr_number']} dry_run={gc.is_dry_run} success={gc.success}")
            w9logger.db_write("system_logs", "INSERT", None, "git_api_response")

        results["test3_git_comment"] = {
            "status":       "PASS",
            "success":      comment_result.success,
            "comment_id":   comment_result.comment_id,
            "comment_url":  comment_result.comment_url,
            "is_dry_run":   comment_result.is_dry_run,
            "http_status":  comment_result.http_status,
            "elapsed_ms":   comment_result.elapsed_ms,
            "elapsed":      time.time() - t3,
        }
        w9logger.success(
            f"TEST 3 PASS: Comment {'[DRY-RUN] simulated' if comment_result.is_dry_run else '[LIVE] posted'} | "
            f"HTTP {comment_result.http_status} | "
            f"URL: {comment_result.comment_url}"
        )

    except Exception as e:
        results["test3_git_comment"] = {"status": "FAIL", "error": str(e)}
        w9logger.error(f"TEST 3 FAIL: {e}")
        import traceback; traceback.print_exc()

    # ════════════════════════════════════════════════════════════════════
    #  TEST 4: History API Simulation — tra cứu DB
    # ════════════════════════════════════════════════════════════════════
    w9logger.separator()
    w9logger.section("TEST 4/5: HISTORY API SIMULATION — Tra cứu lịch sử")
    w9logger.info("Module 3: RESTful API endpoints tra cứu lịch sử")
    w9logger.separator()

    t4 = time.time()
    try:
        from sqlalchemy import select, func, desc
        from backend.database.models import (
            ReviewSession, PullRequest as PR, DiscussionRound as DR,
            SystemLog as SLog, GitComment as GC, AgentConversation as AC,
            Issue as ISS
        )

        async with SessionLocal() as db:

            # ── GET /api/history/prs ───────────────────────────────────
            w9logger.info(">>> GET /api/history/prs?repo=example/myapp&status=open")
            prs = (await db.execute(
                select(PR)
                .where(PR.repo_name == "example/myapp")
                .order_by(desc(PR.review_count))
                .limit(10)
            )).scalars().all()
            w9logger.db_read("pull_requests",
                             "repo=example/myapp ORDER BY review_count DESC LIMIT 10",
                             len(prs))
            for pr in prs:
                w9logger.info(
                    f"  PR #{pr.pr_number} | {pr.repo_name} | status={pr.pr_status} | "
                    f"platform={pr.platform} | additions={pr.additions} | "
                    f"deletions={pr.deletions} | changed_files={pr.changed_files} | "
                    f"review_count={pr.review_count}"
                )

            w9logger.separator()

            # ── GET /api/history/pr/{id}/conversations ─────────────────
            w9logger.info(f">>> GET /api/history/pr/{session_id}/conversations")
            convs = (await db.execute(
                select(AC)
                .where(AC.session_id == session_id)
                .order_by(AC.created_at)
            )).scalars().all()
            w9logger.db_read("agent_conversations",
                             f"session_id={session_id} ORDER BY created_at",
                             len(convs))

            # Nhóm theo agent
            by_agent = {}
            for c in convs:
                by_agent.setdefault(c.agent_name, []).append(c)
            for agent, msgs in by_agent.items():
                w9logger.info(f"  Agent [{agent}]: {len(msgs)} messages")
                for m in msgs[:2]:
                    w9logger.info(
                        f"    [{m.role}][{m.conversation_type}] "
                        f"round={m.round_number} "
                        f"len={len(m.content)} chars"
                    )

            w9logger.separator()

            # ── GET /api/history/pr/{id}/issues ───────────────────────
            w9logger.info(f">>> GET /api/history/pr/{session_id}/issues")
            issues = (await db.execute(
                select(ISS)
                .where(ISS.session_id == session_id)
                .order_by(ISS.severity)
            )).scalars().all()
            w9logger.db_read("issues", f"session_id={session_id}", len(issues))

            sev_dist = {}
            for iss in issues:
                s = iss.agreed_severity or iss.severity
                sev_dist[s] = sev_dist.get(s, 0) + 1
            w9logger.info(f"  Severity distribution: {sev_dist}")
            for iss in issues:
                w9logger.info(
                    f"  [{iss.issue_type.upper()}][{iss.severity.upper()}] "
                    f"{iss.title} | CWE={iss.cwe_id or 'N/A'} | "
                    f"file={iss.file_path}:{iss.line_number} | "
                    f"confidence={iss.confidence:.0%}"
                )

            w9logger.separator()

            # ── GET /api/history/pr/{id}/discussion ───────────────────
            w9logger.info(f">>> GET /api/history/pr/{session_id}/discussion (5 rounds)")
            rounds = (await db.execute(
                select(DR)
                .where(DR.session_id == session_id)
                .order_by(DR.round_number)
            )).scalars().all()
            w9logger.db_read("discussion_rounds",
                             f"session_id={session_id} ORDER BY round_number",
                             len(rounds))
            for r in rounds:
                w9logger.info(
                    f"  Round {r.round_number}: {r.topic} → {r.verdict[:70]}"
                )

            w9logger.separator()

            # ── GET /api/logs?level=INFO ──────────────────────────────
            w9logger.info(">>> GET /api/logs?level=INFO&repo=example/myapp (System Logs audit trail)")
            logs = (await db.execute(
                select(SLog)
                .where(SLog.repo_name == "example/myapp")
                .order_by(desc(SLog.created_at))
                .limit(20)
            )).scalars().all()
            w9logger.db_read("system_logs",
                             "repo=example/myapp ORDER BY created_at DESC LIMIT 20",
                             len(logs))
            for lg in logs:
                w9logger.info(
                    f"  [{lg.level}][{lg.source}] {lg.event_type}: "
                    f"{lg.message[:70]} | http={lg.http_status}"
                )

            w9logger.separator()

            # ── GET /api/history/pr/{id}/git-comments ─────────────────
            w9logger.info(f">>> GET /api/history/pr/{session_id}/git-comments")
            gcs = (await db.execute(
                select(GC).where(GC.session_id == session_id)
            )).scalars().all()
            w9logger.db_read("git_comments", f"session_id={session_id}", len(gcs))
            for gc in gcs:
                status_icon = "OK" if gc.success else "FAIL"
                w9logger.info(
                    f"  [{status_icon}] PR #{gc.pr_number} | platform={gc.platform} | "
                    f"dry_run={gc.is_dry_run} | http={gc.http_status} | "
                    f"url={gc.comment_url}"
                )

            w9logger.separator()

            # ── GET /api/logs/stats ────────────────────────────────────
            w9logger.info(">>> GET /api/logs/stats (thống kê tổng quan)")
            total_sessions   = (await db.execute(select(func.count(ReviewSession.id)))).scalar()
            total_prs        = (await db.execute(select(func.count(PR.id)))).scalar()
            total_issues     = (await db.execute(select(func.count(ISS.id)))).scalar()
            total_convs      = (await db.execute(select(func.count(AC.id)))).scalar()
            total_rounds     = (await db.execute(select(func.count(DR.id)))).scalar()
            total_comments   = (await db.execute(select(func.count(GC.id)))).scalar()
            total_logs_count = (await db.execute(select(func.count(SLog.id)))).scalar()
            ok_comments      = (await db.execute(
                select(func.count(GC.id)).where(GC.success == True)
            )).scalar()

            stats = {
                "ReviewSessions":    total_sessions,
                "PullRequests":      total_prs,
                "DetectedIssues":    total_issues,
                "AgentConversations":total_convs,
                "DiscussionRounds":  total_rounds,
                "GitComments":       total_comments,
                "SuccessfulComments":ok_comments,
                "SystemLogs":        total_logs_count,
            }
            for k, v in stats.items():
                w9logger.info(f"  {k:<24} : {v}")

        results["test4_history_api"] = {
            "status":        "PASS",
            "total_prs":     total_prs,
            "total_issues":  total_issues,
            "total_convs":   total_convs,
            "total_rounds":  total_rounds,
            "total_comments":total_comments,
            "total_logs":    total_logs_count,
            "elapsed":       time.time() - t4,
        }
        w9logger.success(
            f"TEST 4 PASS: History API simulation hoàn thành | "
            f"{total_issues} issues | {total_convs} conversations | "
            f"{total_rounds} discussion rounds | {total_logs_count} system logs"
        )

    except Exception as e:
        results["test4_history_api"] = {"status": "FAIL", "error": str(e)}
        w9logger.error(f"TEST 4 FAIL: {e}")
        import traceback; traceback.print_exc()

    # ════════════════════════════════════════════════════════════════════
    #  TEST 5: Week9PipelineIntegration — Tích hợp vào luồng chính
    # ════════════════════════════════════════════════════════════════════
    w9logger.separator()
    w9logger.section("TEST 5/5: WEEK9 PIPELINE INTEGRATION — Luồng chính")
    w9logger.info("Kiểm tra tích hợp Week9PipelineIntegration.run_post_pipeline()")
    w9logger.separator()

    t5 = time.time()
    try:
        from backend.core.week9_pipeline_integration import Week9PipelineIntegration

        async with SessionLocal() as db:
            integrator = Week9PipelineIntegration(db_session=db)

            # Tạo session mới để test integration
            from backend.database.models import ReviewSession as RS
            new_session = RS(
                pr_number    = 43,
                pr_title     = "fix: Vá lỗi SQL Injection và XSS (Integration Test)",
                pr_url       = "https://github.com/example/myapp/pull/43",
                repo_name    = "example/myapp",
                author       = "security_team",
                status       = "completed",
                overall_score= 72.0,
            )
            db.add(new_session)
            await db.commit()
            await db.refresh(new_session)
            new_sid = new_session.id
            w9logger.db_write("review_sessions", "INSERT", new_sid,
                              "PR #43 (Integration Test)")

            # Tạo report trước (integrator sẽ lấy từ DB)
            from backend.database.models import Report as R
            rpt = R(
                session_id    = new_sid,
                summary       = "Integration test: PR #43 fixed issues",
                full_report   = FINAL_REPORT_MARKDOWN.replace("#42", "#43"),
                total_issues  = 3,
                critical_count= 0,
                high_count    = 1,
                medium_count  = 2,
                recommendation= "APPROVE",
            )
            db.add(rpt)
            await db.commit()

            # Chạy integration
            integration_result = await integrator.run_post_pipeline(
                session_id      = new_sid,
                pr_data         = {**PR_MOCK, "pr_number": 43, "pr_title": "fix: Vá lỗi SQL Injection và XSS"},
                pipeline_result = PIPELINE_RESULT_MOCK,
                github_token    = github_token,
                platform        = "github",
                dry_run         = not github_token,
            )

        w9logger.info("Integration result:")
        for k, v in integration_result.items():
            if k not in ["comment_result"]:
                w9logger.info(f"  {k}: {v}")
        if "comment_result" in integration_result:
            cr = integration_result["comment_result"]
            w9logger.info(f"  comment_result.success:  {cr.get('success')}")
            w9logger.info(f"  comment_result.url:      {cr.get('comment_url')}")
            w9logger.info(f"  comment_result.dry_run:  {cr.get('is_dry_run')}")

        results["test5_integration"] = {
            "status":  "PASS" if integration_result.get("success") else "PARTIAL",
            "steps":   integration_result.get("steps_completed", []),
            "errors":  integration_result.get("errors", []),
            "elapsed": time.time() - t5,
        }
        w9logger.success(
            f"TEST 5 {'PASS' if integration_result.get('success') else 'PARTIAL'}: "
            f"Integration pipeline hoàn thành | "
            f"{len(integration_result.get('steps_completed', []))}/5 bước OK"
        )

    except Exception as e:
        results["test5_integration"] = {"status": "FAIL", "error": str(e)}
        w9logger.error(f"TEST 5 FAIL: {e}")
        import traceback; traceback.print_exc()
    finally:
        await engine.dispose()

    # ════════════════════════════════════════════════════════════════════
    #  TỔNG KẾT
    # ════════════════════════════════════════════════════════════════════
    total_elapsed = time.time() - test_start
    w9logger.separator()
    w9logger.section("TỔNG KẾT TEST SUITE TUẦN 9")

    passed = sum(1 for r in results.values() if r.get("status") == "PASS")
    partial= sum(1 for r in results.values() if r.get("status") == "PARTIAL")
    failed = sum(1 for r in results.values() if r.get("status") == "FAIL")
    total  = len(results)

    w9logger.info(f"  Tổng tests:  {total}")
    w9logger.info(f"  PASS:        {passed}")
    w9logger.info(f"  PARTIAL:     {partial}")
    w9logger.info(f"  FAIL:        {failed}")
    w9logger.info(f"  Thời gian:   {total_elapsed:.1f}s")
    w9logger.separator()

    for test_name, result in results.items():
        status  = result.get("status", "UNKNOWN")
        elapsed = result.get("elapsed", 0)
        icon    = "✅" if status == "PASS" else ("⚠️ " if status == "PARTIAL" else "❌")
        w9logger.info(f"  {icon} {test_name:<32} [{status}] {elapsed:.2f}s")
        if result.get("error"):
            w9logger.error(f"       └─ Error: {result['error']}")

    w9logger.separator()
    w9logger.info(f"Log file đầy đủ: {w9logger.get_log_file_path()}")
    w9logger.info(f"Test DB:         {os.path.join(ROOT, 'test_week9.db')}")

    # Print API endpoints guide
    print(f"\n{C.BOLD}{C.BRIGHT_CYAN}═══════════════════════════════════════════════════════════════{C.RESET}")
    print(f"{C.BOLD}{C.BRIGHT_CYAN}  TUẦN 9 — API ENDPOINTS (sau khi chạy: python backend/main.py){C.RESET}")
    print(f"{C.BOLD}{C.BRIGHT_CYAN}═══════════════════════════════════════════════════════════════{C.RESET}")

    endpoints = [
        ("GET",  "/api/history/prs",                             "Danh sách PRs (filter: repo, status, author)"),
        ("GET",  "/api/history/prs/{owner}/{repo}/{pr_number}",  "Lịch sử đầy đủ của một PR"),
        ("GET",  "/api/history/pr/{session_id}/conversations",   "Lịch sử hội thoại Agent (filter: agent, type)"),
        ("GET",  "/api/history/pr/{session_id}/issues",          "DetectedIssues sau thảo luận (filter: type, sev)"),
        ("GET",  "/api/history/pr/{session_id}/discussion",      "5 vòng thảo luận chéo"),
        ("GET",  "/api/history/pr/{session_id}/report",          "Final Report (format: json|markdown)"),
        ("GET",  "/api/history/pr/{session_id}/git-comments",    "Lịch sử comment GitHub/GitLab"),
        ("GET",  "/api/logs",                                    "System Logs (filter: level, source, event)"),
        ("GET",  "/api/logs/stats",                              "Thống kê tổng quan hệ thống"),
        ("POST", "/api/git/post-comment",                        "POST Final Report lên GitHub PR comment"),
        ("GET",  "/api/git/check-connection",                    "Kiểm tra kết nối GitHub/GitLab API"),
    ]
    for method, path, desc in endpoints:
        color = C.BRIGHT_GREEN if method == "GET" else C.BRIGHT_YELLOW
        print(f"  {color}{C.BOLD}{method:<5}{C.RESET} {C.BRIGHT_CYAN}{path:<50}{C.RESET} {desc}")

    print(f"\n{C.BOLD}{C.BRIGHT_GREEN}{'=' * 65}")
    print(f"  TUẦN 9 HOÀN THÀNH! Pass: {passed}/{total} | Time: {total_elapsed:.1f}s")
    print(f"{'=' * 65}{C.RESET}\n")

    return results


# ══════════════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Test suite Tuần 9 — DevSecOps Multi-Agent System"
    )
    parser.add_argument(
        "--live-token",
        metavar="TOKEN",
        default=None,
        help="GitHub PAT token để dùng LIVE mode. Bỏ qua → Dry-run/Mock mode."
    )
    args = parser.parse_args()

    print(f"\n{C.BOLD}{C.BRIGHT_YELLOW}Khởi động Test Suite Tuần 9...{C.RESET}")
    if args.live_token:
        print(f"{C.BRIGHT_GREEN}Mode: LIVE (sẽ POST comment thật lên GitHub){C.RESET}\n")
    else:
        print(f"{C.BRIGHT_CYAN}Mode: DRY-RUN/MOCK (an toàn để test local, không cần token){C.RESET}\n")

    # Đảm bảo thư mục tồn tại
    for d in ["logs", "reports"]:
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)

    try:
        asyncio.run(run_week9_test_suite(github_token=args.live_token))
    except KeyboardInterrupt:
        print(f"\n{C.BRIGHT_RED}Test bị dừng bởi người dùng.{C.RESET}")
        sys.exit(0)
    except Exception as e:
        print(f"\n{C.BRIGHT_RED}Lỗi nghiêm trọng: {e}{C.RESET}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
