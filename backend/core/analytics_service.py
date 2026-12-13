# -*- coding: utf-8 -*-
"""
Analytics & FAQ Mining Service — Tuần 10
════════════════════════════════════════════════════════════════════════════════
Thuật toán phân tích dữ liệu từ bảng lịch sử hội thoại (AgentConversations)
và danh sách vấn đề phát hiện (DetectedIssues / issues, test_results, pull_requests):

1. Thống kê & xếp hạng:
   - Tỷ lệ lỗi Logic vs Lỗ hổng Bảo mật
   - Top các lỗ hổng bảo mật lặp lại nhiều nhất (SQL Injection, XSS, Plaintext, CSRF...)
   - Top các lỗi logic hay gặp nhất (Division by Zero, Missing Validation, Unhandled Exceptions...)
   - Phân bố mức độ nghiêm trọng (Critical, High, Medium, Low)
   - Kết quả Pass/Fail Unit Test và tỷ lệ thành công

2. Tự động sinh & cập nhật FAQ:
   - Trích xuất câu hỏi từ AgentConversations và các pattern lỗi lặp lại
   - Phân loại theo danh mục: Security, Logic, Testing, CI/CD
   - Cung cấp hướng dẫn khắc phục nhanh (Code Sai vs Code Chuẩn, liên kết CWE)
   - Lưu trữ / đồng bộ vào bảng FAQEntry

3. Đo lường tốc độ truy vấn & ghi log vào logs/week10_dashboard_async.log
"""
import time
import json
import re
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, and_

from core.week10_logger import w10logger
from database.models import (
    Issue, AgentConversation, TestResult, ReviewSession,
    PullRequest, FAQEntry, Report, DiscussionRound
)


class AnalyticsService:
    """Service phân tích thống kê và khai phá FAQ thông minh cho Web Dashboard."""

    # Từ điển tri thức mẫu về cách khắc phục chuẩn cho các lỗi/lỗ hổng phổ biến
    KNOWLEDGE_BASE = {
        "sql_injection": {
            "category": "security",
            "cwe": "CWE-89",
            "owasp": "A03:2021 - Injection",
            "question": "Làm thế nào để phòng chống triệt để tấn công SQL Injection trong các truy vấn cơ sở dữ liệu?",
            "answer": "Tuyệt đối không dùng string concatenation (cộng chuỗi) hoặc f-string trực tiếp với input của user. Luôn dùng Parameterized Queries (Truy vấn tham số hóa) hoặc ORM (như SQLAlchemy, Django ORM). Parameterization tách biệt hoàn toàn giữa câu lệnh SQL và dữ liệu đầu vào.",
            "example_bad": '# ❌ LỖI BẢO MẬT: Nối chuỗi trực tiếp cho phép inject \' OR 1=1--\nquery = f"SELECT * FROM users WHERE username=\'{username}\' AND password=\'{password}\'"\ncursor.execute(query)',
            "example_good": '# ✅ KHẮC PHỤC CHUẨN: Dùng parameterized query\nquery = "SELECT * FROM users WHERE username = %s AND password_hash = %s"\ncursor.execute(query, (username, hashed_password))',
            "quick_fix": "Sử dụng Parameterized Queries hoặc ORM Prepared Statements. Validate định dạng input bằng whitelist regex."
        },
        "xss": {
            "category": "security",
            "cwe": "CWE-79",
            "owasp": "A03:2021 - Injection",
            "question": "Làm sao để ngăn chặn lỗ hổng Cross-Site Scripting (XSS) khi render dữ liệu do người dùng nhập lên giao diện Web?",
            "answer": "Áp dụng Context-Aware HTML Escaping (thoát ký tự HTML nguy hiểm như <, >, &, \", \') trước khi chèn vào DOM. Tránh dùng các hàm nguy hiểm như innerHTML, document.write() hoặc filter '| safe' trong template engine. Kèm theo cấu hình Content-Security-Policy (CSP) header.",
            "example_bad": '<!-- ❌ LỖI BẢO MẬT: Tắt auto-escaping bằng | safe -->\n<div class="user-bio">\n  {{ user.bio | safe }}\n</div>',
            "example_good": '<!-- ✅ KHẮC PHỤC CHUẨN: Dùng auto-escaping mặc định -->\n<div class="user-bio">\n  {{ user.bio | e }}  {# Hoặc để mặc định của Jinja2/React #}\n</div>',
            "quick_fix": "Bỏ cờ safe/raw HTML rendering. Sử dụng DOMPurify trên client và Content-Security-Policy HTTP headers."
        },
        "plaintext_password": {
            "category": "security",
            "cwe": "CWE-256",
            "owasp": "A02:2021 - Cryptographic Failures",
            "question": "Tại sao không được lưu mật khẩu người dùng dạng Plaintext và chuẩn mã hóa mật khẩu an toàn hiện nay là gì?",
            "answer": "Lưu mật khẩu thô (plaintext) vi phạm tiêu chuẩn bảo mật cơ bản. Khi bị rò rỉ cơ sở dữ liệu (data breach), toàn bộ tài khoản sẽ bị chiếm đoạt. Cần sử dụng thuật toán băm mật khẩu có Salt và Work Factor mạnh như bcrypt, Argon2 hoặc PBKDF2.",
            "example_bad": '# ❌ LỖI BẢO MẬT: Lưu mật khẩu thô vào database\ndef register(username, password):\n    db.insert({"user": username, "password": password})',
            "example_good": '# ✅ KHẮC PHỤC CHUẨN: Hash mật khẩu với bcrypt kèm salt ngẫu nhiên\nimport bcrypt\n\ndef register(username, password):\n    salt = bcrypt.gensalt(rounds=12)\n    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)\n    db.insert({"user": username, "password_hash": hashed.decode("utf-8")})',
            "quick_fix": "Áp dụng thư viện bcrypt/argon2cffi để băm mật khẩu với salt trước khi lưu vào DB."
        },
        "csrf": {
            "category": "security",
            "cwe": "CWE-352",
            "owasp": "A01:2021 - Broken Access Control",
            "question": "Cross-Site Request Forgery (CSRF) hoạt động như thế nào và cách thiết lập phòng chống trong ứng dụng Web?",
            "answer": "CSRF lừa trình duyệt của nạn nhân gửi request trái phép có kèm cookie phiên làm việc tới website mục tiêu. Cách phòng chống: Sử dụng Anti-CSRF Token bí mật dạng Synchronizer Token Pattern cho mọi request thay đổi trạng thái (POST/PUT/DELETE) và gắn thuộc tính SameSite=Lax/Strict cho Cookie.",
            "example_bad": '<!-- ❌ LỖI: Form POST không có CSRF token kiểm tra -->\n<form action="/api/transfer-money" method="POST">\n  <input name="amount" value="1000" />\n  <button type="submit">Chuyển tiền</button>\n</form>',
            "example_good": '<!-- ✅ KHẮC PHỤC: Nhúng CSRF token bảo vệ -->\n<form action="/api/transfer-money" method="POST">\n  <input type="hidden" name="csrf_token" value="{{ csrf_token() }}" />\n  <input name="amount" value="1000" />\n  <button type="submit">Chuyển tiền</button>\n</form>',
            "quick_fix": "Kích hoạt CSRF middleware (vd: csrf-protect trong FastAPI/Flask) và cấu hình SameSite Cookie."
        },
        "hardcoded_secret": {
            "category": "security",
            "cwe": "CWE-798",
            "owasp": "A07:2021 - Identification and Authentication Failures",
            "question": "Làm cách nào quản lý các khóa bí mật (API Keys, Secret Key, DB Credentials) an toàn thay vì hardcode trong mã nguồn?",
            "answer": "Tuyệt đối không lưu secret, token, private key vào source code vì sẽ bị commit lên Git repository. Hãy lưu các giá trị này vào Environment Variables (.env) và dùng các công cụ quản lý bí mật như HashiCorp Vault, AWS Secrets Manager hoặc GitHub Actions Secrets.",
            "example_bad": '# ❌ LỖI: Hardcode SECRET_KEY trực tiếp trong file code\nSECRET_KEY = "super_secret_jwt_key_2026_xyz"\nDATABASE_URL = "postgres://root:password123@localhost/prod"',
            "example_good": '# ✅ KHẮC PHỤC: Đọc an toàn từ Environment Variables\nimport os\nfrom dotenv import load_dotenv\nload_dotenv()\n\nSECRET_KEY = os.environ.get("SECRET_KEY")\nif not SECRET_KEY:\n    raise ValueError("Thiếu biến môi trường SECRET_KEY!")',
            "quick_fix": "Sử dụng python-dotenv hoặc Pydantic BaseSettings đọc biến môi trường; thêm file .env vào .gitignore."
        },
        "division_by_zero": {
            "category": "logic",
            "cwe": "CWE-369",
            "owasp": "Logic Error",
            "question": "Cách xử lý an toàn để tránh lỗi ZeroDivisionError hoặc chia cho giá trị rỗng/bằng 0 gây crash hệ thống?",
            "answer": "Luôn kiểm tra mẫu số (divisor / denominator) trước khi thực hiện phép chia, hoặc bọc trong khối try-except để bắt ngoại lệ ZeroDivisionError và cung cấp giá trị mặc định fallback hợp lý.",
            "example_bad": '# ❌ LỖI LOGIC: Không kiểm tra mẫu số có thể bằng 0\ndef calculate_discount(price, quantity):\n    return price / quantity  # Crash nếu quantity == 0',
            "example_good": '# ✅ KHẮC PHỤC CHUẨN: Validate mẫu số trước khi chia\ndef calculate_discount(price, quantity):\n    if not quantity or quantity <= 0:\n        return 0.0\n    return round(price / quantity, 2)',
            "quick_fix": "Thêm điều kiện kiểm tra `if divisor == 0: return default_value` hoặc xử lý exception."
        },
        "missing_validation": {
            "category": "logic",
            "cwe": "CWE-20",
            "owasp": "Data Validation",
            "question": "Làm thế nào để đảm bảo tính toàn vẹn dữ liệu và tránh các lỗi logic do thiếu kiểm tra đầu vào (Input Validation)?",
            "answer": "Sử dụng schema validation mạnh mẽ như Pydantic (trong Python/FastAPI) hoặc Joi/Zod (trong Node.js). Định nghĩa rõ ràng kiểu dữ liệu, giới hạn min/max, chuỗi regex cho email/sđt thay vì chỉ tin tưởng dữ liệu từ client gửi lên.",
            "example_bad": '# ❌ LỖI: Nhận dữ liệu không kiểm tra kiểu và miền giá trị\ndef update_user_profile(data):\n    user.age = data["age"]  # age có thể âm hoặc là chuỗi ký tự',
            "example_good": '# ✅ KHẮC PHỤC: Sử dụng Pydantic Model với validator\nfrom pydantic import BaseModel, Field\n\nclass UserProfileSchema(BaseModel):\n    name: str = Field(..., min_length=2, max_length=100)\n    age: int = Field(..., ge=1, le=120)',
            "quick_fix": "Tận dụng Pydantic models để validate tự động tại tầng Controller/API."
        }
    }

    async def get_faq_and_stats(self, db: AsyncSession, repo_name: Optional[str] = None,
                                repo_names: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Thuật toán phân tích tổng hợp:
        1. Phân loại & đếm tỷ lệ lỗi Logic vs Bảo mật
        2. Xếp hạng Top các lỗi logic & lỗ hổng bảo mật
        3. Phân bố mức độ nghiêm trọng
        4. Thống kê tỷ lệ Pass/Fail Unit Test
        5. Tự động trích xuất FAQ từ các vấn đề lặp lại và lịch sử hội thoại
        6. Đo lường thời gian thực thi thuật toán và ghi log
        """
        start_time = time.time()
        w10logger.separator()
        w10logger.info(f"BẮT ĐẦU PHÂN TÍCH THỐNG KÊ & FAQ | Repo: {repo_name or 'TẤT CẢ REPOSITORIES'}")

        # ── 1. Đọc danh sách Issues ──────────────────────────────────────────
        issue_query = select(Issue)
        if repo_name or repo_names is not None:
            issue_query = issue_query.join(ReviewSession)
            if repo_name:
                issue_query = issue_query.where(ReviewSession.repo_name == repo_name)
            else:
                issue_query = issue_query.where(ReviewSession.repo_name.in_(repo_names))

        issue_rows = (await db.execute(issue_query)).scalars().all()
        total_issues = len(issue_rows)

        # ── 2. Phân tích Tỷ lệ Logic vs Security ─────────────────────────────
        logic_issues = [i for i in issue_rows if (i.issue_type or "").lower() == "logic"]
        security_issues = [i for i in issue_rows if (i.issue_type or "").lower() == "security"]
        other_issues = [i for i in issue_rows if (i.issue_type or "").lower() not in ["logic", "security"]]

        logic_count = len(logic_issues)
        security_count = len(security_issues)

        logic_pct = round((logic_count / total_issues * 100), 1) if total_issues > 0 else 0.0
        security_pct = round((security_count / total_issues * 100), 1) if total_issues > 0 else 0.0

        # ── 3. Phân bố mức độ nghiêm trọng (Severity) ─────────────────────────
        severity_dist = {"critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
        for i in issue_rows:
            sev = (i.agreed_severity or i.severity or "medium").lower()
            if sev in severity_dist:
                severity_dist[sev] += 1
            else:
                severity_dist["medium"] += 1

        # ── 4. Xếp hạng Top Lỗ hổng Bảo mật & Lỗi Logic ───────────────────────
        vuln_counts: Dict[str, Dict[str, Any]] = {}
        logic_counts: Dict[str, Dict[str, Any]] = {}

        for i in issue_rows:
            title_lower = (i.title or "").lower()
            desc_lower = (i.description or "").lower()
            combined = f"{title_lower} {desc_lower}"
            cwe = i.cwe_id or "CWE-Unknown"
            sev = i.agreed_severity or i.severity or "medium"

            if (i.issue_type or "").lower() == "security":
                # Nhận diện loại lỗ hổng
                category_key = "Lỗ hổng bảo mật chung"
                if "sql injection" in combined or "sqli" in combined or "cwe-89" in combined:
                    category_key = "SQL Injection (CWE-89)"
                elif "xss" in combined or "cross-site scripting" in combined or "cwe-79" in combined:
                    category_key = "Cross-Site Scripting (XSS - CWE-79)"
                elif "plaintext" in combined or "plain text" in combined or "cwe-256" in combined or "password" in combined:
                    category_key = "Plaintext Password Storage (CWE-256)"
                elif "csrf" in combined or "cross-site request forgery" in combined or "cwe-352" in combined:
                    category_key = "CSRF Protection Missing (CWE-352)"
                elif "secret" in combined or "hardcoded" in combined or "cwe-798" in combined:
                    category_key = "Hardcoded Secret / API Key (CWE-798)"
                else:
                    category_key = i.title or "Security Vulnerability"

                if category_key not in vuln_counts:
                    vuln_counts[category_key] = {
                        "name": category_key,
                        "count": 0,
                        "cwe": cwe,
                        "severity": sev,
                        "files": set()
                    }
                vuln_counts[category_key]["count"] += 1
                if i.file_path:
                    vuln_counts[category_key]["files"].add(i.file_path)

            else:
                # Nhận diện lỗi logic
                logic_key = "Lỗi logic code"
                if "division by zero" in combined or "zerodivision" in combined or "chia cho 0" in combined:
                    logic_key = "Division by Zero (Chia cho 0)"
                elif "validation" in combined or "validate" in combined or "kiểm tra đầu vào" in combined:
                    logic_key = "Thiếu Input Validation"
                elif "null" in combined or "none" in combined or "attributeerror" in combined:
                    logic_key = "Null/None Pointer Exception"
                elif "magic number" in combined:
                    logic_key = "Hardcoded Magic Numbers"
                elif "logging" in combined or "logger" in combined:
                    logic_key = "Thiếu Logging / Exception Silent"
                else:
                    logic_key = i.title or "Logic Issue"

                if logic_key not in logic_counts:
                    logic_counts[logic_key] = {
                        "name": logic_key,
                        "count": 0,
                        "severity": sev,
                        "files": set()
                    }
                logic_counts[logic_key]["count"] += 1
                if i.file_path:
                    logic_counts[logic_key]["files"].add(i.file_path)

        # Chuyển đổi và sắp xếp Top
        top_vulnerabilities = sorted(
            [
                {
                    "name": v["name"],
                    "count": v["count"],
                    "cwe": v["cwe"],
                    "severity": v["severity"],
                    "percentage": round(v["count"] / (security_count or 1) * 100, 1),
                    "affected_files": list(v["files"])[:3]
                }
                for v in vuln_counts.values()
            ],
            key=lambda x: x["count"],
            reverse=True
        )

        top_logic_errors = sorted(
            [
                {
                    "name": l["name"],
                    "count": l["count"],
                    "severity": l["severity"],
                    "percentage": round(l["count"] / (logic_count or 1) * 100, 1),
                    "affected_files": list(l["files"])[:3]
                }
                for l in logic_counts.values()
            ],
            key=lambda x: x["count"],
            reverse=True
        )

        # ── 5. Thống kê Unit Test Results ─────────────────────────────────────
        test_query = select(TestResult)
        if repo_name or repo_names is not None:
            test_query = test_query.join(ReviewSession)
            if repo_name:
                test_query = test_query.where(ReviewSession.repo_name == repo_name)
            else:
                test_query = test_query.where(ReviewSession.repo_name.in_(repo_names))

        test_rows = (await db.execute(test_query)).scalars().all()
        total_tests = len(test_rows)
        passed_tests = sum(1 for t in test_rows if (t.status or "").lower() == "passed")
        failed_tests = sum(1 for t in test_rows if (t.status or "").lower() == "failed")
        pass_rate_pct = round((passed_tests / total_tests * 100), 1) if total_tests > 0 else 100.0

        avg_test_exec_time = 0.0
        if total_tests > 0:
            exec_times = [t.execution_time for t in test_rows if t.execution_time is not None]
            if exec_times:
                avg_test_exec_time = round(sum(exec_times) / len(exec_times) * 1000, 2)  # ms

        # ── 6. Thống kê PullRequests & Review Sessions ────────────────────────
        pr_query = select(PullRequest)
        if repo_name:
            pr_query = pr_query.where(PullRequest.repo_name == repo_name)
        elif repo_names is not None:
            pr_query = pr_query.where(PullRequest.repo_name.in_(repo_names))
        pr_rows = (await db.execute(pr_query)).scalars().all()
        total_prs = len(pr_rows)

        session_query = select(ReviewSession)
        if repo_name:
            session_query = session_query.where(ReviewSession.repo_name == repo_name)
        elif repo_names is not None:
            session_query = session_query.where(ReviewSession.repo_name.in_(repo_names))
        session_rows = (await db.execute(session_query)).scalars().all()
        total_sessions = len(session_rows)

        avg_score = 0.0
        if total_sessions > 0:
            scores = [s.overall_score for s in session_rows if s.overall_score is not None]
            if scores:
                avg_score = round(sum(scores) / len(scores), 1)

        # ── 7. Tự động Khai phá & Đồng bộ FAQ từ Tri thức & Hội thoại ──────────
        faq_list = await self._generate_and_sync_faqs(db, issue_rows)

        elapsed_ms = (time.time() - start_time) * 1000

        # Log vào file và console theo chuẩn bắt buộc Tuần 10
        w10logger.analytics_query(
            "FAQ_AND_STATS",
            total_records=total_issues + total_tests + total_prs,
            elapsed_ms=elapsed_ms,
            details=f"Logic: {logic_count} | Sec: {security_count} | Tests: {total_tests} | FAQs: {len(faq_list)}"
        )
        w10logger.separator()

        return {
            "summary": {
                "total_pull_requests": total_prs,
                "total_review_sessions": total_sessions,
                "total_detected_issues": total_issues,
                "logic_issue_count": logic_count,
                "security_issue_count": security_count,
                "logic_percentage": logic_pct,
                "security_percentage": security_pct,
                "total_tests": total_tests,
                "tests_passed": passed_tests,
                "tests_failed": failed_tests,
                "test_pass_rate_percent": pass_rate_pct,
                "average_score": avg_score,
                "query_elapsed_ms": round(elapsed_ms, 2),
                "analyzed_at": datetime.utcnow().isoformat()
            },
            "issue_ratio": {
                "logic_count": logic_count,
                "security_count": security_count,
                "other_count": len(other_issues),
                "logic_percentage": logic_pct,
                "security_percentage": security_pct
            },
            "severity_distribution": severity_dist,
            "top_vulnerabilities": top_vulnerabilities,
            "top_logic_errors": top_logic_errors,
            "test_statistics": {
                "total": total_tests,
                "passed": passed_tests,
                "failed": failed_tests,
                "pass_rate_percent": pass_rate_pct,
                "avg_execution_time_ms": avg_test_exec_time
            },
            "faqs": faq_list,
            "recommendations": [
                f"Đã phát hiện {security_count} lỗ hổng bảo mật. Cần tập trung giải quyết nhóm {top_vulnerabilities[0]['name'] if top_vulnerabilities else 'Injection'}.",
                f"Tỷ lệ Unit Test Pass đạt {pass_rate_pct}%. Nên bổ sung các test cases cho boundary điều kiện chia 0 và xác thực dữ liệu.",
                "Kích hoạt middleware kiểm tra bảo mật tự động trong CI/CD pipeline trước khi tạo PR."
            ]
        }

    async def _generate_and_sync_faqs(self, db: AsyncSession, issues: List[Issue]) -> List[Dict[str, Any]]:
        """
        Sinh danh sách FAQ động dựa trên tần suất lỗi thực tế được phát hiện,
        kết hợp lưu vào cơ sở dữ liệu bảng FAQEntry.
        """
        # Đếm tần suất lỗi tương ứng với KNOWLEDGE_BASE keys
        freq_map = {k: 0 for k in self.KNOWLEDGE_BASE.keys()}
        for issue in issues:
            text = f"{(issue.title or '')} {(issue.description or '')} {(issue.cwe_id or '')}".lower()
            if "sql" in text or "injection" in text or "cwe-89" in text:
                freq_map["sql_injection"] += 1
            if "xss" in text or "scripting" in text or "cwe-79" in text:
                freq_map["xss"] += 1
            if "plaintext" in text or "plain text" in text or "cwe-256" in text or ("password" in text and "hash" in text):
                freq_map["plaintext_password"] += 1
            if "csrf" in text or "cwe-352" in text:
                freq_map["csrf"] += 1
            if "secret" in text or "hardcode" in text or "cwe-798" in text:
                freq_map["hardcoded_secret"] += 1
            if "division by zero" in text or "zerodivision" in text or "cwe-369" in text:
                freq_map["division_by_zero"] += 1
            if "validation" in text or "validate" in text or "cwe-20" in text:
                freq_map["missing_validation"] += 1

        faq_results = []
        for key, knowledge in self.KNOWLEDGE_BASE.items():
            occ = max(freq_map.get(key, 0), 1)  # Tối thiểu 1 lần xuất hiện làm mẫu tri thức
            
            # Cập nhật hoặc lưu vào DB FAQEntry
            try:
                existing = (await db.execute(
                    select(FAQEntry).where(
                        FAQEntry.category == knowledge["category"],
                        FAQEntry.question == knowledge["question"]
                    )
                )).scalar_one_or_none()

                if existing:
                    existing.occurrence_count = max(existing.occurrence_count, occ)
                    existing.last_seen = datetime.utcnow()
                else:
                    new_faq = FAQEntry(
                        category=knowledge["category"],
                        question=knowledge["question"],
                        answer=knowledge["answer"],
                        occurrence_count=occ,
                        related_cwe=knowledge["cwe"],
                        example_bad=knowledge["example_bad"],
                        example_good=knowledge["example_good"],
                    )
                    db.add(new_faq)
            except Exception as e:
                w10logger.warning(f"Không thể lưu FAQ vào DB: {e}")

            faq_results.append({
                "key": key,
                "category": knowledge["category"],
                "question": knowledge["question"],
                "answer": knowledge["answer"],
                "related_cwe": knowledge["cwe"],
                "owasp_category": knowledge.get("owasp", ""),
                "occurrence_count": occ,
                "example_bad": knowledge["example_bad"],
                "example_good": knowledge["example_good"],
                "quick_fix": knowledge["quick_fix"]
            })

        try:
            await db.commit()
        except Exception:
            await db.rollback()

        # Sắp xếp FAQ theo mức độ xuất hiện nhiều nhất
        faq_results.sort(key=lambda x: x["occurrence_count"], reverse=True)
        return faq_results


# Singleton instance
analytics_service = AnalyticsService()

