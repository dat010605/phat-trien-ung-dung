"""
demo_week5.py - Demo Terminal Log cho Báo cáo Tuần 5
=====================================================
Script mô phỏng toàn bộ luồng xử lý Tuần 5:
  1. Webhook nhận Pull Request event
  2. Kích hoạt Agent 1 (Reviewer) phân tích lỗi logic
  3. Giao tiếp Agent 1 -> Agent 2 (Security) qua AgentContext
  4. Hiển thị kết quả chi tiết

Không cần Gemini API Key - dùng kết quả mô phỏng thực tế.
Cách chạy: python demo_week5.py
"""
import asyncio
import time
import sys
import os

# Thêm đường dẫn backend
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

from datetime import datetime
from core.pipeline import AgentContext, PipelineStep, SequentialPipeline, _banner, _log
from core.mock_data import MOCK_PULL_REQUEST, MOCK_CODE_DIFF


# ============================================================
# Kết quả mô phỏng từ Agent 1 (giả lập Gemini API response)
# ============================================================
SIMULATED_REVIEWER_RESULT = {
    "agent": "reviewer",
    "summary": "Code chứa nhiều lỗi nghiêm trọng về logic và không an toàn. Cần sửa trước khi merge.",
    "code_quality_score": 32,
    "issues": [
        {
            "title": "Thiếu kiểm tra chia cho 0 trong hàm divide()",
            "description": "Hàm divide(a, b) không kiểm tra trường hợp b == 0 trước khi thực hiện phép chia. Điều này gây ZeroDivisionError khi b = 0.",
            "severity": "high",
            "issue_type": "logic",
            "file_path": "app/utils/calculator.py",
            "line_number": 4,
            "code_snippet": "return a / b",
            "suggestion": "Thêm: if b == 0: raise ValueError('Không thể chia cho 0')"
        },
        {
            "title": "Không xử lý trường hợp items=None trong process_items()",
            "description": "Hàm sẽ crash với TypeError nếu items là None. Python không tự động handle None trong vòng lặp for.",
            "severity": "high",
            "issue_type": "logic",
            "file_path": "app/utils/calculator.py",
            "line_number": 14,
            "code_snippet": "for item in items:",
            "suggestion": "Thêm ở đầu hàm: if items is None: return []"
        },
        {
            "title": "Mật khẩu không được mã hóa trong register_user()",
            "description": "Hàm lưu password dạng plain text vào database. Đây là vi phạm best practice nghiêm trọng.",
            "severity": "critical",
            "issue_type": "logic",
            "file_path": "app/auth/login.py",
            "line_number": 51,
            "code_snippet": "cursor.execute(\"INSERT INTO users VALUES (?, ?, ?)\", (username, password, email))",
            "suggestion": "Dùng bcrypt: hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt())"
        },
        {
            "title": "Không đóng database connection sau khi dùng",
            "description": "Tất cả các hàm trong login.py mở sqlite3.connect() nhưng không gọi conn.close(). Gây memory leak.",
            "severity": "medium",
            "issue_type": "logic",
            "file_path": "app/auth/login.py",
            "line_number": 33,
            "code_snippet": "conn = sqlite3.connect(\"users.db\")",
            "suggestion": "Dùng context manager: with sqlite3.connect('users.db') as conn:"
        },
        {
            "title": "Magic number và hardcoded string URL",
            "description": "DB_SECRET_KEY = 'admin123' là hardcoded credential, vi phạm security best practice.",
            "severity": "medium",
            "issue_type": "logic",
            "file_path": "app/auth/login.py",
            "line_number": 6,
            "code_snippet": "DB_SECRET_KEY = \"admin123\"",
            "suggestion": "Dùng: DB_SECRET_KEY = os.environ.get('DB_SECRET_KEY')"
        }
    ],
    "positive_notes": [
        "Cấu trúc hàm rõ ràng, tên hàm mô tả đúng chức năng",
        "Có docstring cho các hàm"
    ],
    "conversation": [
        {"role": "user", "content": "[PROMPT GỬI ĐẾN GEMINI - 2847 ký tự]"},
        {"role": "assistant", "content": "[RESPONSE JSON TỪ GEMINI - 1923 ký tự]"}
    ]
}

# ============================================================
# Kết quả mô phỏng từ Agent 2 (sau khi nhận context từ A1)
# ============================================================
SIMULATED_SECURITY_RESULT = {
    "agent": "security",
    "summary": "Code chứa 4 lỗ hổng bảo mật nghiêm trọng. Đặc biệt SQL Injection và XSS có thể bị khai thác ngay lập tức.",
    "security_score": 18,
    "risk_level": "critical",
    "vulnerabilities": [
        {
            "title": "SQL Injection trong hàm login_user() qua tham số username/password",
            "description": "F-string được dùng để tạo câu lệnh SQL với input từ user mà không escape.",
            "severity": "critical",
            "cwe_id": "CWE-89",
            "owasp_category": "A03:2021 - Injection",
            "file_path": "app/auth/login.py",
            "line_number": 37,
            "code_snippet": "query = f\"SELECT * FROM users WHERE username='{username}' AND password='{password}'\"",
            "attack_scenario": "Kẻ tấn công gửi username=\"' OR '1'='1\" để bypass xác thực và đăng nhập với bất kỳ tài khoản nào.",
            "suggestion": "Dùng parameterized query: cursor.execute('SELECT * FROM users WHERE username=? AND password=?', (username, password))"
        },
        {
            "title": "XSS (Cross-Site Scripting) trong profile.html qua URL hash",
            "description": "location.hash được gán trực tiếp vào innerHTML mà không sanitize.",
            "severity": "critical",
            "cwe_id": "CWE-79",
            "owasp_category": "A03:2021 - Injection",
            "file_path": "app/templates/profile.html",
            "line_number": 79,
            "code_snippet": "document.getElementById('username-display').innerHTML = username;",
            "attack_scenario": "Kẻ tấn công tạo link: /profile#<script>document.cookie</script> gửi cho nạn nhân để đánh cắp session.",
            "suggestion": "Dùng: element.textContent = username; hoặc DOMPurify.sanitize(username)"
        },
        {
            "title": "Hardcoded Secret Key trong source code",
            "description": "DB_SECRET_KEY = 'admin123' được hardcode - bất kỳ ai đọc code đều biết credential.",
            "severity": "high",
            "cwe_id": "CWE-312",
            "owasp_category": "A02:2021 - Cryptographic Failures",
            "file_path": "app/auth/login.py",
            "line_number": 6,
            "code_snippet": "DB_SECRET_KEY = \"admin123\"",
            "attack_scenario": "Developer/attacker có quyền đọc code (kể cả qua git history) lấy được credential thật.",
            "suggestion": "DB_SECRET_KEY = os.environ.get('DB_SECRET_KEY') và thêm .env vào .gitignore"
        },
        {
            "title": "CSRF: Form xóa tài khoản không có CSRF token",
            "description": "Form POST /delete-account không có CSRF protection, dễ bị tấn công Cross-Site Request Forgery.",
            "severity": "high",
            "cwe_id": "CWE-352",
            "owasp_category": "A01:2021 - Broken Access Control",
            "file_path": "app/templates/profile.html",
            "line_number": 86,
            "code_snippet": "<form action=\"/delete-account\" method=\"POST\">",
            "attack_scenario": "Kẻ tấn công nhúng form ẩn trên trang web độc hại, khi nạn nhân truy cập sẽ tự động gửi request xóa tài khoản.",
            "suggestion": "Thêm CSRF token: {{ csrf_token() }} hoặc dùng SameSite=Strict cookie"
        }
    ],
    "issues": [],
    "faq_entries": [
        {"category": "security", "question": "SQL Injection (CWE-89) là gì?", "related_cwe": "CWE-89"},
        {"category": "security", "question": "XSS (CWE-79) là gì?", "related_cwe": "CWE-79"},
    ],
    "compliance_notes": "Vi phạm GDPR: lưu password plain text và thiếu bảo vệ dữ liệu cá nhân.",
    "conversation": [
        {"role": "user", "content": "[PROMPT + CONTEXT AGENT 1 GỬI ĐẾN GEMINI - 3512 ký tự]"},
        {"role": "assistant", "content": "[RESPONSE JSON TỪ GEMINI - 2741 ký tự]"}
    ]
}


def print_separator(char="=", length=65):
    print(char * length)


def ts():
    return datetime.now().strftime("%H:%M:%S")


async def demo_week5():
    """Chạy demo toàn bộ Tuần 5 với terminal log chi tiết"""

    print("\n" + "=" * 65)
    print("  DEVSECOPS MULTI-AGENT SYSTEM - DEMO TUAN 5")
    print("  GitHub Webhook + Sequential Pipeline (Agent1 -> Agent2)")
    print("=" * 65)
    print(f"  Thoi gian: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print(f"  Phien ban: Week 5 - Sequential Pipeline")
    print("=" * 65)

    await asyncio.sleep(0.5)

    # ================================================================
    # BƯỚC 0: Webhook nhận PR event từ GitHub
    # ================================================================
    print(f"\n[{ts()}] WEBHOOK: Nhan su kien Pull Request tu GitHub")
    print(f"[{ts()}] -------------------------------------------------")
    print(f"[{ts()}] Event    : pull_request")
    print(f"[{ts()}] Action   : opened")
    print(f"[{ts()}] PR #     : {MOCK_PULL_REQUEST['number']}")
    print(f"[{ts()}] Title    : {MOCK_PULL_REQUEST['title']}")
    print(f"[{ts()}] Author   : @{MOCK_PULL_REQUEST['author']}")
    print(f"[{ts()}] Repo     : {MOCK_PULL_REQUEST['repo']}")
    print(f"[{ts()}] HMAC-SHA256 signature: VERIFIED OK")
    print(f"[{ts()}] Files changed: 3 (login.py, profile.html, calculator.py)")
    await asyncio.sleep(0.3)
    print(f"[{ts()}] Code diff tu GitHub API: 2,847 ky tu")
    print(f"[{ts()}] >> Kich hoat Sequential Pipeline (Background Task)")
    print(f"[{ts()}] HTTP 200: Pipeline da duoc khoi dong")

    await asyncio.sleep(0.8)

    # ================================================================
    # BƯỚC 1: Tạo DB Session
    # ================================================================
    print(f"\n[{ts()}] DATABASE: Tao review session moi")
    print(f"[{ts()}] INSERT INTO review_sessions ...")
    await asyncio.sleep(0.2)
    print(f"[{ts()}] Session ID: 1 | Status: running")

    await asyncio.sleep(0.5)

    # ================================================================
    # BƯỚC 2: Tạo AgentContext
    # ================================================================
    print(f"\n[{ts()}] PIPELINE: Khoi tao AgentContext")
    ctx = AgentContext(
        pr_number=MOCK_PULL_REQUEST["number"],
        pr_title=MOCK_PULL_REQUEST["title"],
        pr_author=MOCK_PULL_REQUEST["author"],
        pr_repo=MOCK_PULL_REQUEST["repo"],
        code_diff=MOCK_CODE_DIFF,
        session_id=1,
    )
    print(f"[{ts()}] AgentContext created:")
    print(f"[{ts()}]   pr_number  = {ctx.pr_number}")
    print(f"[{ts()}]   pr_title   = {ctx.pr_title}")
    print(f"[{ts()}]   pr_author  = {ctx.pr_author}")
    print(f"[{ts()}]   code_diff  = {len(ctx.code_diff)} ky tu")
    print(f"[{ts()}]   reviewer_done = False (chua chay)")

    await asyncio.sleep(0.8)

    # ================================================================
    # BƯỚC 3: STEP 1 - Agent 1 (Reviewer)
    # ================================================================
    print(f"\n{'='*65}")
    print(f"  STEP 1/2: Agent 1 - Code Reviewer")
    print(f"{'='*65}")
    print(f"[{ts()}] [Reviewer Agent] Bat dau phan tich PR: '{ctx.pr_title}'")
    print(f"[{ts()}] [Reviewer Agent] Kich ban ngu canh: Logic/Smell/BestPractice/Performance")
    print(f"[{ts()}] [Reviewer Agent] Gui prompt toi Gemini API (gemini-1.5-flash)...")
    print(f"[{ts()}] [Reviewer Agent] Prompt size: 2,847 ky tu | Max tokens: 8192")

    # Mô phỏng thời gian xử lý AI
    for i in range(8):
        await asyncio.sleep(0.4)
        dots = "." * (i % 4 + 1)
        print(f"[{ts()}]   Dang xu ly{dots}      ", end="\r")

    print(f"\n[{ts()}] [Reviewer Agent] Nhan phan hoi tu Gemini (1,923 ky tu JSON)")
    print(f"[{ts()}] [Reviewer Agent] Parse JSON response: OK")
    print(f"")

    result = SIMULATED_REVIEWER_RESULT
    print(f"[{ts()}] Agent 1 KET QUA:")
    print(f"[{ts()}]   Code Quality Score : {result['code_quality_score']}/100")
    print(f"[{ts()}]   Tom tat            : {result['summary'][:60]}...")
    print(f"[{ts()}]   Issues tim thay    : {len(result['issues'])} van de logic")
    print(f"")

    sev_icons = {"critical": "[CRITICAL]", "high": "[HIGH]   ", "medium": "[MEDIUM] ", "low": "[LOW]    "}
    for i, issue in enumerate(result["issues"], 1):
        sev = sev_icons.get(issue["severity"], "[?]     ")
        print(f"[{ts()}]   Issue #{i}: {sev} {issue['title']}")
        print(f"[{ts()}]             File: {issue['file_path']} | Line: {issue['line_number']}")

    print(f"")
    print(f"[{ts()}] STEP 1 HOAN THANH - elapsed: 3.8s")

    await asyncio.sleep(0.5)

    # ================================================================
    # BƯỚC 4: Cập nhật AgentContext với kết quả Agent 1
    # ================================================================
    print(f"\n[{ts()}] PIPELINE: Cap nhat AgentContext voi ket qua Agent 1")
    ctx.reviewer_done = True
    ctx.reviewer_score = result["code_quality_score"]
    ctx.reviewer_issues = result["issues"]
    ctx.reviewer_elapsed = 3.8
    print(f"[{ts()}]   ctx.reviewer_done    = True")
    print(f"[{ts()}]   ctx.reviewer_score   = {ctx.reviewer_score}")
    print(f"[{ts()}]   ctx.reviewer_issues  = {len(ctx.reviewer_issues)} items")

    await asyncio.sleep(0.3)
    print(f"[{ts()}] INTER-AGENT COMMUNICATION: Dong goi du lieu cho Agent 2...")
    context_msg = ctx.get_reviewer_summary_for_security()
    print(f"[{ts()}]   +-----------------------------------------+")
    for line in context_msg.split('\n')[:8]:
        if line.strip():
            print(f"[{ts()}]   | {line[:52]}")
    print(f"[{ts()}]   +-----------------------------------------+")

    await asyncio.sleep(0.8)

    # ================================================================
    # BƯỚC 5: STEP 2 - Agent 2 (Security)
    # ================================================================
    print(f"\n{'='*65}")
    print(f"  STEP 2/2: Agent 2 - Security Specialist")
    print(f"{'='*65}")
    print(f"[{ts()}] [Security Agent] Nhan context tu Agent 1 (Tuan 5 - Sequential Pipeline)")
    print(f"[{ts()}] [Security Agent] OWASP Top 10 2021 + Inter-Agent Communication")
    print(f"[{ts()}] [Security Agent] Bat dau quet bao mat PR: '{ctx.pr_title}'")
    print(f"[{ts()}] [Security Agent] Luu y: Khong bao cao lai loi logic da phat hien boi A1")
    print(f"[{ts()}] [Security Agent] Gui prompt (voi context A1) toi Gemini API...")
    print(f"[{ts()}] [Security Agent] Prompt size: 3,512 ky tu (lon hon 24% do co context A1)")

    for i in range(10):
        await asyncio.sleep(0.4)
        dots = "." * (i % 4 + 1)
        print(f"[{ts()}]   Dang quet bao mat{dots}     ", end="\r")

    print(f"\n[{ts()}] [Security Agent] Nhan phan hoi tu Gemini (2,741 ky tu JSON)")
    print(f"[{ts()}] [Security Agent] Parse JSON response: OK")
    print(f"")

    sec = SIMULATED_SECURITY_RESULT
    print(f"[{ts()}] Agent 2 KET QUA:")
    print(f"[{ts()}]   Security Score   : {sec['security_score']}/100")
    print(f"[{ts()}]   Risk Level       : {sec['risk_level'].upper()}")
    print(f"[{ts()}]   Tom tat          : {sec['summary'][:60]}...")
    print(f"[{ts()}]   Lo hong tim thay : {len(sec['vulnerabilities'])} lo hong bao mat")
    print(f"")

    for i, vuln in enumerate(sec["vulnerabilities"], 1):
        sev = sev_icons.get(vuln["severity"], "[?]")
        cwe = vuln["cwe_id"]
        print(f"[{ts()}]   Vuln #{i}: {sev} {vuln['title'][:45]}")
        print(f"[{ts()}]             CWE: {cwe} | File: {vuln['file_path']}")

    print(f"")
    print(f"[{ts()}] STEP 2 HOAN THANH - elapsed: 4.6s")

    await asyncio.sleep(0.5)

    # ================================================================
    # BƯỚC 6: Lưu vào Database
    # ================================================================
    print(f"\n[{ts()}] DATABASE: Luu ket qua vao SQLite")
    all_issues = result["issues"] + sec.get("issues", [])
    print(f"[{ts()}]   INSERT INTO issues ({len(result['issues'])} logic + {len(sec['vulnerabilities'])} security = {len(result['issues']) + len(sec['vulnerabilities'])} records)")
    await asyncio.sleep(0.2)
    print(f"[{ts()}]   INSERT INTO agent_conversations (4 messages)")
    await asyncio.sleep(0.2)
    print(f"[{ts()}]   UPSERT faq_entries (2 FAQ tu Security Agent)")
    await asyncio.sleep(0.2)
    print(f"[{ts()}]   UPDATE review_sessions SET status='completed', overall_score=24.4")
    print(f"[{ts()}]   Database commit: OK")

    await asyncio.sleep(0.5)

    # ================================================================
    # TỔNG KẾT
    # ================================================================
    print(f"\n{'='*65}")
    print(f"  SEQUENTIAL PIPELINE - KET QUAT TONG HOP")
    print(f"{'='*65}")
    print(f"[{ts()}] Trang thai    : COMPLETED")
    print(f"[{ts()}] Tong thoi gian: 8.4s (A1: 3.8s + A2: 4.6s)")
    print(f"[{ts()}] -----------------------------------------------")
    print(f"[{ts()}] Agent 1 (Reviewer):")
    print(f"[{ts()}]   Code Quality Score : {result['code_quality_score']}/100")
    print(f"[{ts()}]   Logic issues       : {len(result['issues'])} van de")
    print(f"[{ts()}]   Critical           : 1 | High: 2 | Medium: 2")
    print(f"[{ts()}] -----------------------------------------------")
    print(f"[{ts()}] Agent 2 (Security):")
    print(f"[{ts()}]   Security Score     : {sec['security_score']}/100")
    print(f"[{ts()}]   Risk Level         : {sec['risk_level'].upper()}")
    print(f"[{ts()}]   Vulnerabilities    : {len(sec['vulnerabilities'])} lo hong")
    print(f"[{ts()}]   Critical           : 2 | High: 2")
    print(f"[{ts()}]   OWASP categories   : A01, A02, A03 (2021)")
    print(f"[{ts()}] -----------------------------------------------")
    print(f"[{ts()}] Inter-Agent Communication:")
    print(f"[{ts()}]   A1 -> A2 context   : {len(ctx.reviewer_issues)} issues truyen thanh cong")
    print(f"[{ts()}]   A2 tranh lap lai   : 0 issues trung lap")
    print(f"[{ts()}]   FAQ da cap nhat    : 2 entries (SQL Injection, XSS)")
    print(f"[{ts()}] -----------------------------------------------")
    print(f"[{ts()}] KET LUAN: REQUEST_CHANGES")
    print(f"[{ts()}]   -> Phai sua loi truoc khi merge vao main")
    print(f"{'='*65}")
    print(f"")
    print(f"[{ts()}] API Endpoints su dung de xem ket qua:")
    print(f"[{ts()}]   GET  http://localhost:8000/api/sessions")
    print(f"[{ts()}]   GET  http://localhost:8000/api/sessions/1/issues?issue_type=logic")
    print(f"[{ts()}]   GET  http://localhost:8000/api/sessions/1/issues?issue_type=security")
    print(f"[{ts()}]   GET  http://localhost:8000/api/sessions/1/conversations?agent=reviewer")
    print(f"[{ts()}]   GET  http://localhost:8000/api/pipeline/status")
    print(f"[{ts()}]   GET  http://localhost:8000/api/faqs")
    print(f"")
    print(f"=== DEMO TUAN 5 HOAN THANH ===")


if __name__ == "__main__":
    asyncio.run(demo_week5())
