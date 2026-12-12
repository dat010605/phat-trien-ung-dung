# -*- coding: utf-8 -*-
"""
demo_week8.py — Script gia lap Tuan 8: Multi-Agent Discussion & Sandbox Runner
================================================================================
Chay hoan toan OFFLINE (khong can API Key / GitHub) voi du lieu mock phong phu.

Cách chạy:
    python demo_week8.py

Output:
    - Terminal: log màu sắc chi tiết từng bước
    - File:     logs/week8_multi_agent_discussion.log
    - File:     reports/PR42_final_report_<timestamp>.md
"""
import asyncio
import sys
import os
import time
import json
import io

# Fix UTF-8 output on Windows
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    os.environ["PYTHONUTF8"] = "1"

# Thêm backend vào path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend"))

from core.logger import logger, Colors
from core.sandbox_runner import SandboxRunner, SandboxResult
from core.discussion_orchestrator import DiscussionOrchestrator
from core.final_report_generator import FinalReportGenerator


# ══════════════════════════════════════════════════════════════
#  MOCK DATA — Dữ liệu giả lập phong phú
# ══════════════════════════════════════════════════════════════

MOCK_PR_INFO = {
    "number": 42,
    "title": "feat: Thêm hệ thống xác thực người dùng",
    "url": "https://github.com/example/myapp/pull/42",
    "repo": "example/myapp",
    "author": "developer_nguyen",
    "base_branch": "main",
    "head_branch": "feature/user-auth",
}

# ─── Mock Agent 1 Output (Reviewer) ───────────────────────────
MOCK_REVIEWER_RESULT = {
    "agent": "reviewer",
    "summary": (
        "Phát hiện nhiều lỗi logic nghiêm trọng: thiếu kiểm tra chia cho 0, "
        "không validate input âm, không handle None. Code chưa sẵn sàng production."
    ),
    "code_quality_score": 35,
    "issues": [
        {
            "title": "Lỗi chia cho 0 trong hàm divide()",
            "description": "Hàm divide() không kiểm tra b == 0 trước khi thực hiện phép chia. Gây ZeroDivisionError khi b = 0.",
            "severity": "high",
            "file_path": "app/utils/calculator.py",
            "line_number": 100,
            "suggestion": "Thêm kiểm tra: `if b == 0: raise ValueError('Không thể chia cho 0')`",
            "issue_type": "logic",
        },
        {
            "title": "Không validate input âm trong calculate_discount()",
            "description": "discount_percent có thể âm hoặc >100, gây giá sau discount sai lệch.",
            "severity": "medium",
            "file_path": "app/utils/calculator.py",
            "line_number": 105,
            "suggestion": "Validate: `if not (0 <= discount_percent <= 100): raise ValueError(...)`",
            "issue_type": "logic",
        },
        {
            "title": "NoneType error trong process_items() khi items là None",
            "description": "Nếu `items` là None, vòng lặp `for item in items` sẽ raise TypeError.",
            "severity": "medium",
            "file_path": "app/utils/calculator.py",
            "line_number": 112,
            "suggestion": "Thêm guard: `if items is None: return []`",
            "issue_type": "logic",
        },
        {
            "title": "Hardcoded secret key trong module",
            "description": "DB_SECRET_KEY = 'admin123' hardcoded trong source code.",
            "severity": "critical",
            "file_path": "app/auth/login.py",
            "line_number": 28,
            "suggestion": "Dùng biến môi trường: `os.environ.get('DB_SECRET_KEY')`",
            "issue_type": "logic",
        },
        {
            "title": "Kết nối database không được đóng",
            "description": "conn = sqlite3.connect(...) nhưng không có conn.close() hay context manager.",
            "severity": "medium",
            "file_path": "app/auth/login.py",
            "line_number": 33,
            "suggestion": "Dùng `with sqlite3.connect(...) as conn:` để tự động đóng connection.",
            "issue_type": "logic",
        },
        {
            "title": "Thiếu type hint trong function signatures",
            "description": "Không có type annotations cho parameters và return types.",
            "severity": "low",
            "file_path": "app/auth/login.py",
            "line_number": 31,
            "suggestion": "Thêm type hints: `def login_user(username: str, password: str) -> dict:`",
            "issue_type": "logic",
        },
    ],
    "positive_notes": [
        "Cấu trúc module phân chia hợp lý (auth, templates, utils)",
        "Có docstring cho các functions chính",
    ],
    "conversation": [],
}

# ─── Mock Agent 2 Output (Security) ───────────────────────────
MOCK_SECURITY_RESULT = {
    "agent": "security",
    "summary": (
        "Phát hiện 3 lỗ hổng bảo mật nghiêm trọng: 2x SQL Injection, 1x XSS. "
        "Thêm CSRF vulnerability và lưu mật khẩu plaintext. Risk: CRITICAL."
    ),
    "security_score": 20,
    "risk_level": "critical",
    "vulnerabilities": [
        {
            "title": "SQL Injection trong login_user()",
            "description": "Query được xây dựng bằng f-string với user input không được sanitize. Attacker có thể bypass authentication.",
            "severity": "critical",
            "cwe_id": "CWE-89",
            "owasp_category": "A03:2021 - Injection",
            "file_path": "app/auth/login.py",
            "suggestion": "Dùng parameterized query: `cursor.execute('SELECT * FROM users WHERE username=? AND password=?', (username, password))`",
            "attack_scenario": "Input: `' OR 1=1 --` để bypass authentication hoàn toàn",
        },
        {
            "title": "SQL Injection trong get_user_profile()",
            "description": "user_id được nhúng trực tiếp vào SQL query. Attacker có thể dump toàn bộ database.",
            "severity": "critical",
            "cwe_id": "CWE-89",
            "owasp_category": "A03:2021 - Injection",
            "file_path": "app/auth/login.py",
            "suggestion": "Dùng parameterized: `cursor.execute('SELECT * FROM users WHERE id=?', (user_id,))`",
            "attack_scenario": "Input: `1 UNION SELECT * FROM admin_table --`",
        },
        {
            "title": "Cross-Site Scripting (XSS) trong profile.html",
            "description": "innerHTML được gán trực tiếp từ location.hash mà không sanitize. Kẻ tấn công có thể inject JavaScript.",
            "severity": "high",
            "cwe_id": "CWE-79",
            "owasp_category": "A03:2021 - Injection",
            "file_path": "app/templates/profile.html",
            "suggestion": "Dùng `textContent` thay vì `innerHTML`, hoặc sanitize với DOMPurify.",
            "attack_scenario": "URL: `profile.html#<img src=x onerror=alert(document.cookie)>`",
        },
        {
            "title": "Mật khẩu lưu dạng plaintext",
            "description": "register_user() lưu mật khẩu trực tiếp vào database không có hashing.",
            "severity": "critical",
            "cwe_id": "CWE-256",
            "owasp_category": "A02:2021 - Cryptographic Failures",
            "file_path": "app/auth/login.py",
            "suggestion": "Dùng bcrypt: `bcrypt.hashpw(password.encode(), bcrypt.gensalt())`",
            "attack_scenario": "Nếu database bị leak, toàn bộ mật khẩu user bị lộ",
        },
        {
            "title": "CSRF vulnerability trong form xóa tài khoản",
            "description": "Form POST không có CSRF token, dễ bị tấn công Cross-Site Request Forgery.",
            "severity": "high",
            "cwe_id": "CWE-352",
            "owasp_category": "A01:2021 - Broken Access Control",
            "file_path": "app/templates/profile.html",
            "suggestion": "Thêm CSRF token vào form và validate phía server.",
            "attack_scenario": "Attacker tạo trang web độc hại có form auto-submit đến /delete-account",
        },
    ],
    "issues": [],
    "faq_entries": [],
    "conversation": [],
}

# ─── Mock Agent 3 Output (QA) ─────────────────────────────────
MOCK_QA_RESULT = {
    "agent": "qa",
    "summary": "Sinh 3 test suite với 12 test case cho Python/pytest. Tập trung vào logic errors.",
    "test_framework": "pytest",
    "test_coverage_estimate": 72,
    "tests_passed": 0,
    "tests_failed": 0,
    "test_results": [],
    "notes": "Các test được sinh dựa trên AAA pattern cho calculator.py và login.py",
    "conversation": [],
    # Raw test suites để Sandbox Runner chạy thực
    "test_suites_raw": [
        {
            "name": "TestCalculator",
            "test_code": """\
import pytest

def divide(a, b):
    # BUG: thiếu kiểm tra b == 0
    return a / b

def calculate_discount(price, discount_percent):
    discounted = price - (price * discount_percent / 100)
    return discounted

def process_items(items):
    results = []
    for item in items:
        if item['active'] == True:
            results.append(item['name'].upper())
    return results


class TestDivide:
    def test_divide_normal(self):
        # Arrange
        a, b = 10, 2
        # Act
        result = divide(a, b)
        # Assert
        assert result == 5.0

    def test_divide_by_zero_raises(self):
        # Sẽ FAIL vì hàm chưa handle ZeroDivisionError
        with pytest.raises((ValueError, ZeroDivisionError)):
            divide(10, 0)

    def test_divide_negative(self):
        assert divide(-10, 2) == -5.0

    def test_discount_normal(self):
        assert calculate_discount(100, 20) == 80.0

    def test_discount_zero(self):
        assert calculate_discount(100, 0) == 100.0

    def test_discount_negative_should_raise(self):
        # FAIL: hàm không validate negative
        result = calculate_discount(100, -10)
        assert result == 100.0, f"Expected 100, got {result}"

    def test_process_items_normal(self):
        items = [{"active": True, "name": "apple"}, {"active": False, "name": "banana"}]
        result = process_items(items)
        assert result == ["APPLE"]

    def test_process_items_none_raises(self):
        # FAIL: hàm không handle None
        with pytest.raises(TypeError):
            process_items(None)

    def test_process_items_empty(self):
        assert process_items([]) == []
""",
        },
        {
            "name": "TestLoginLogic",
            "test_code": """\
import pytest
from unittest.mock import patch, MagicMock

# Mock database functions
def login_user_safe(username, password, db_cursor):
    \"\"\"Version đã fix SQL injection\"\"\"
    db_cursor.execute(
        "SELECT * FROM users WHERE username=? AND password=?",
        (username, password)
    )
    return db_cursor.fetchone()

def login_user_vuln(username, password):
    \"\"\"Version có SQL injection (simulate)\"\"\"
    query = f"SELECT * FROM users WHERE username='{username}' AND password='{password}'"
    # Simulate: trả về user nếu không phải injection
    if "'" in username or "'" in password:
        return None  # simplified
    return {"id": 1, "username": username}


class TestLoginUser:
    def test_login_success(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = {"id": 1, "username": "admin"}
        result = login_user_safe("admin", "password123", mock_cursor)
        assert result is not None
        assert result["username"] == "admin"

    def test_login_fail_wrong_password(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        result = login_user_safe("admin", "wrongpass", mock_cursor)
        assert result is None

    def test_sql_injection_attempt(self):
        # Vulnerable version sẽ fail với injection
        malicious_input = "' OR 1=1 --"
        result = login_user_vuln(malicious_input, "anything")
        # Với version lỗi, có thể trả về user mà không cần password đúng
        assert result is None, "SQL Injection không được phép thành công!"

    def test_empty_username(self):
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        result = login_user_safe("", "", mock_cursor)
        assert result is None
""",
        },
        {
            "name": "TestSecurityHelpers",
            "test_code": """\
import pytest
import hashlib

def hash_password_insecure(password):
    \"\"\"BAD: dùng MD5 để hash password\"\"\"
    return hashlib.md5(password.encode()).hexdigest()

def hash_password_secure(password, salt="random_salt_123"):
    \"\"\"BETTER: dùng SHA256 với salt\"\"\"
    return hashlib.sha256((password + salt).encode()).hexdigest()

def sanitize_html(text):
    \"\"\"Simple HTML sanitizer\"\"\"
    return (text
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#x27;"))


class TestPasswordHashing:
    def test_md5_hash_is_deterministic(self):
        h1 = hash_password_insecure("password")
        h2 = hash_password_insecure("password")
        assert h1 == h2

    def test_md5_is_weak_same_hash(self):
        # Demonstrate MD5 weakness: known rainbow table
        known_md5 = "5f4dcc3b5aa765d61d8327deb882cf99"  # MD5 of "password"
        assert hash_password_insecure("password") == known_md5

    def test_sha256_with_salt(self):
        h = hash_password_secure("mypassword")
        assert len(h) == 64  # SHA256 = 64 hex chars
        assert h != hash_password_insecure("mypassword")

    def test_sanitize_xss(self):
        xss_input = '<script>alert("XSS")</script>'
        sanitized = sanitize_html(xss_input)
        assert "<script>" not in sanitized
        assert "alert" in sanitized  # nội dung text vẫn còn

    def test_sanitize_normal_text(self):
        normal = "Hello World 123"
        assert sanitize_html(normal) == normal

    def test_sanitize_empty_string(self):
        assert sanitize_html("") == ""
""",
        },
    ],
}


# ══════════════════════════════════════════════════════════════
#  MAIN SIMULATION FUNCTION
# ══════════════════════════════════════════════════════════════

async def run_week8_simulation():
    """Chạy giả lập đầy đủ Tuần 8."""

    # ── Banner ───────────────────────────────────────────────
    banner = f"""
{Colors.BOLD}{Colors.BRIGHT_CYAN}
╔══════════════════════════════════════════════════════════════════╗
║       DevSecOps Multi-Agent System — TUẦN 8 DEMO               ║
║  Sandbox Runner + Multi-Agent Discussion + Final Report         ║
╚══════════════════════════════════════════════════════════════════╝
{Colors.RESET}"""
    print(banner)

    logger.section("KHỞI ĐỘNG HỆ THỐNG TUẦN 8")
    logger.info(f"Pull Request: #{MOCK_PR_INFO['number']} — {MOCK_PR_INFO['title']}")
    logger.info(f"Repository: {MOCK_PR_INFO['repo']} | Author: {MOCK_PR_INFO['author']}")
    logger.info(f"Log file: {logger.get_log_file_path()}")
    logger.separator()

    simulation_start = time.time()

    # ════════════════════════════════════════════════════════
    # BƯỚC 1: Agent 3 → Sandbox Runner
    # ════════════════════════════════════════════════════════
    logger.section("BƯỚC 1: SANDBOX RUNNER — Thực thi Unit Tests")
    logger.sandbox("Agent 3 (QA) đã sinh test suites, bắt đầu chạy trong sandbox...")
    logger.sandbox(f"Framework: {MOCK_QA_RESULT['test_framework']} | "
                   f"Suites: {len(MOCK_QA_RESULT.get('test_suites_raw', []))}")
    logger.separator()

    sandbox = SandboxRunner(timeout=60)
    sandbox_results: list[SandboxResult] = []

    test_suites = MOCK_QA_RESULT.get("test_suites_raw", [])

    for i, suite in enumerate(test_suites, 1):
        logger.sandbox(f"[{i}/{len(test_suites)}] Suite: '{suite['name']}'")
        result = sandbox.run_suite(suite, framework="pytest")
        sandbox_results.append(result)
        await asyncio.sleep(0.1)  # visual pause

    # Tổng kết sandbox
    total_pass = sum(r.passed  for r in sandbox_results)
    total_fail = sum(r.failed  for r in sandbox_results)
    total_err  = sum(r.errors  for r in sandbox_results)
    total_time = sum(r.execution_time for r in sandbox_results)

    logger.separator()
    logger.success(f"Sandbox hoàn tất | ✅ {total_pass} passed | ❌ {total_fail} failed | "
                   f"💥 {total_err} errors | ⏱ {total_time:.2f}s tổng")

    # Cập nhật QA result với số liệu sandbox thực
    MOCK_QA_RESULT["tests_passed"] = total_pass
    MOCK_QA_RESULT["tests_failed"] = total_fail + total_err

    # ════════════════════════════════════════════════════════
    # BƯỚC 2: Multi-Agent Discussion
    # ════════════════════════════════════════════════════════
    logger.separator()
    logger.section("BƯỚC 2: MULTI-AGENT DISCUSSION — Thảo luận chéo 5 vòng")
    logger.discuss("3 Agent bắt đầu đối chiếu kết quả và thảo luận...")
    logger.separator()

    orchestrator = DiscussionOrchestrator(use_ai_moderation=False)

    consensus = await orchestrator.run_discussion(
        reviewer_result=MOCK_REVIEWER_RESULT,
        security_result=MOCK_SECURITY_RESULT,
        qa_result=MOCK_QA_RESULT,
        sandbox_results=sandbox_results,
        pr_info=MOCK_PR_INFO,
    )

    # ════════════════════════════════════════════════════════
    # BƯỚC 3: Final Report Generator
    # ════════════════════════════════════════════════════════
    logger.separator()
    logger.section("BƯỚC 3: FINAL REPORT GENERATOR — Xuất báo cáo Markdown")
    logger.report("Bắt đầu tổng hợp toàn bộ kết quả...")
    logger.separator()

    report_gen = FinalReportGenerator()
    report_data = report_gen.generate(
        pr_info=MOCK_PR_INFO,
        reviewer_result=MOCK_REVIEWER_RESULT,
        security_result=MOCK_SECURITY_RESULT,
        qa_result=MOCK_QA_RESULT,
        sandbox_results=sandbox_results,
        consensus=consensus,
    )

    # ════════════════════════════════════════════════════════
    # TỔNG KẾT CUỐI
    # ════════════════════════════════════════════════════════
    total_elapsed = time.time() - simulation_start

    logger.section("TỔNG KẾT DEMO TUẦN 8")
    logger.success(f"✅ Toàn bộ pipeline Tuần 8 hoàn thành trong {total_elapsed:.1f}s")
    logger.separator()

    logger.success(f"📊 Kết quả Sandbox:")
    logger.success(f"   - {len(sandbox_results)} test suites đã chạy")
    logger.success(f"   - {total_pass} passed | {total_fail + total_err} failed")

    logger.success(f"\n💬 Kết quả Thảo luận:")
    logger.success(f"   - 5 vòng thảo luận chéo hoàn tất")
    logger.success(f"   - {consensus.total_issues_before} → {consensus.total_issues_after} issues (đã lọc FP)")
    logger.success(f"   - False Positive rate: {consensus.false_positive_rate}%")
    logger.success(f"   - Overall Score: {consensus.overall_score}/100")
    logger.success(f"   - Risk Level: {consensus.overall_risk.upper()}")
    logger.success(f"   - Recommendation: {consensus.recommendation}")

    logger.success(f"\n📄 Final Report:")
    logger.success(f"   - File: {report_data['file_path']}")
    logger.success(f"   - Kích thước: {len(report_data['full_report']):,} ký tự")

    logger.separator()
    logger.info(f"📁 Log file: {logger.get_log_file_path()}")

    # In summary ra màn hình
    print(f"\n{Colors.BOLD}{Colors.BRIGHT_GREEN}{'═' * 70}")
    print(f"  SUMMARY: {report_data['summary']}")
    print(f"{'═' * 70}{Colors.RESET}\n")

    # Issue breakdown
    crit_count = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "critical")
    high_count = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "high")
    med_count  = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "medium")
    low_count  = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "low")

    print(f"{Colors.BOLD}Issues được xác nhận:{Colors.RESET}")
    if crit_count: print(f"  🔴 Critical: {crit_count}")
    if high_count: print(f"  🟠 High:     {high_count}")
    if med_count:  print(f"  🟡 Medium:   {med_count}")
    if low_count:  print(f"  🔵 Low:      {low_count}")
    if consensus.false_positives:
        print(f"  🚫 False Positives loại bỏ: {len(consensus.false_positives)}")

    print(f"\n{Colors.BRIGHT_CYAN}📄 Báo cáo Markdown: {report_data['file_path']}{Colors.RESET}")
    print(f"{Colors.BRIGHT_CYAN}📝 Log file: {logger.get_log_file_path()}{Colors.RESET}\n")

    return {
        "sandbox_results": [r.to_dict() for r in sandbox_results],
        "consensus": consensus,
        "report": report_data,
        "elapsed": total_elapsed,
    }


# ══════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print(f"\n{Colors.BOLD}{Colors.BRIGHT_YELLOW}Đang khởi động Demo Tuần 8...{Colors.RESET}\n")

    # Đảm bảo thư mục tồn tại
    for d in ["logs", "reports"]:
        os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), d),
                    exist_ok=True)

    try:
        asyncio.run(run_week8_simulation())
    except KeyboardInterrupt:
        print(f"\n{Colors.BRIGHT_RED}⚠ Demo bị dừng bởi người dùng.{Colors.RESET}")
        sys.exit(0)
    except Exception as e:
        print(f"\n{Colors.BRIGHT_RED}❌ Lỗi không mong đợi: {e}{Colors.RESET}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
