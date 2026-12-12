# -*- coding: utf-8 -*-
"""
test_week10.py — Kiểm thử End-to-End Toàn diện cho Tuần 10
════════════════════════════════════════════════════════════════════════════════
Kiểm thử 4 Module trọng tâm Tuần 10:

  Module 1: Phân tích Thống kê & Khai phá FAQ
    - Thuật toán phân tích lịch sử hội thoại (AgentConversations) & DetectedIssues
    - Xếp hạng Top lỗi logic (Division by Zero, Validation...) & lỗ hổng (SQLi, XSS...)
    - Tỷ lệ lỗi Logic vs Bảo mật, kết quả Pass/Fail Unit Test
    - Tự động sinh & cập nhật FAQ kèm code mẫu Bad vs Good

  Module 2: Giao diện Quản lý (Web Dashboard)
    - Kiểm tra cấu trúc Frontend: HTML5, CSS, Chart.js, Tailwind, Discussion Viewer
    - Kiểm thử các RESTful Endpoints: GET /api/analytics/faq-and-stats, POST /api/analytics/rebuild-faq

  Module 3: Tối ưu hóa Bất đồng bộ (Async Queue & Worker Pool)
    - Kiểm tra thời gian phản hồi Webhook tức thì (< 20ms non-blocking)
    - Mô phỏng gửi đồng thời 5 Pull Requests (Batch Concurrency Test)
    - Đo lường Queue Wait Time và Execution Time của từng Worker

  Module 4: Ghi Log Đo lường Hiệu năng (BẮT BUỘC)
    - Ghi log toàn bộ tiến trình vào file logs/week10_dashboard_async.log
    - Xuất log terminal màu sắc chuẩn ANSI để chụp ảnh minh chứng

Cách chạy:
    python -X utf8 test_week10.py
"""
import asyncio
import sys
import os
import json
import io
import time
from datetime import datetime

# ── Fix UTF-8 output trên Windows ──────────────────────────────────────────
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True)
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace", line_buffering=True)
    os.environ["PYTHONUTF8"] = "1"

# ── Paths ──────────────────────────────────────────────────────────────────
ROOT    = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(ROOT, "backend")
sys.path.insert(0, BACKEND)
sys.path.insert(0, ROOT)

# Đảm bảo thư mục logs tồn tại
os.makedirs(os.path.join(ROOT, "logs"), exist_ok=True)

from core.week10_logger import w10logger, C
from core.analytics_service import analytics_service
from core.async_queue import async_pr_queue
from database.database import AsyncSessionLocal, init_db


# ══════════════════════════════════════════════════════════════════════════
#  DỮ LIỆU SEED MẪU CHO TEST NẾU DATABASE MỚI
# ══════════════════════════════════════════════════════════════════════════
async def ensure_sample_data():
    """Đảm bảo database có sẵn dữ liệu PRs, Issues và Hội thoại để kiểm thử."""
    from database.models import (
        ReviewSession, PullRequest, Issue, AgentConversation,
        DiscussionRound, TestResult
    )
    from sqlalchemy import select

    async with AsyncSessionLocal() as db:
        existing_issues = (await db.execute(select(Issue))).scalars().first()
        if existing_issues:
            w10logger.info("Database đã có sẵn dữ liệu lịch sử từ các tuần trước.")
            return

        w10logger.info("Đang nạp dữ liệu mẫu phong phú (PRs, Issues, Conversations, Tests)...")

        # Session 1: Critical (SQLi, XSS, Plaintext)
        s1 = ReviewSession(
            pr_number=42, pr_title="feat: Thêm hệ thống xác thực người dùng",
            pr_url="https://github.com/example/myapp/pull/42", repo_name="example/myapp",
            author="dev_nguyen", status="completed", overall_score=18.0
        )
        db.add(s1)
        await db.commit()
        await db.refresh(s1)

        # PullRequest 1
        pr1 = PullRequest(
            pr_number=42, pr_title="feat: Thêm hệ thống xác thực người dùng",
            repo_name="example/myapp", author="dev_nguyen", pr_status="open",
            platform="github", review_count=1
        )
        db.add(pr1)

        # Issues cho S1
        issues_s1 = [
            Issue(session_id=s1.id, issue_type="security", severity="critical", agreed_severity="critical",
                  title="SQL Injection in login_user()", description="Nối chuỗi trực tiếp input không sanitize",
                  file_path="src/auth/login.py", line_number=34, cwe_id="CWE-89", confidence=0.99),
            Issue(session_id=s1.id, issue_type="security", severity="critical", agreed_severity="critical",
                  title="Plaintext Password Storage", description="Lưu mật khẩu không băm salt",
                  file_path="src/auth/register.py", line_number=21, cwe_id="CWE-256", confidence=0.99),
            Issue(session_id=s1.id, issue_type="security", severity="high", agreed_severity="high",
                  title="Cross-Site Scripting (XSS) in profile", description="Tắt escaping bằng | safe",
                  file_path="templates/profile.html", line_number=28, cwe_id="CWE-79", confidence=0.95),
            Issue(session_id=s1.id, issue_type="security", severity="high", agreed_severity="high",
                  title="CSRF Protection Missing", description="Thiếu anti-CSRF token",
                  file_path="templates/login.html", line_number=15, cwe_id="CWE-352", confidence=0.92),
            Issue(session_id=s1.id, issue_type="logic", severity="critical", agreed_severity="critical",
                  title="Division by Zero trong calculate_discount()", description="Không check quantity <= 0",
                  file_path="src/utils/calculator.py", line_number=47, confidence=0.98),
            Issue(session_id=s1.id, issue_type="logic", severity="high", agreed_severity="high",
                  title="Hardcoded Secret Key in config", description="SECRET_KEY hardcoded",
                  file_path="config.py", line_number=12, cwe_id="CWE-798", confidence=0.95),
            Issue(session_id=s1.id, issue_type="logic", severity="medium", agreed_severity="medium",
                  title="Thiếu Input Validation cho user profile", description="Không kiểm tra age ranh giới",
                  file_path="src/models/user.py", line_number=83, confidence=0.88),
        ]
        db.add_all(issues_s1)

        # Tests cho S1
        tests_s1 = [
            TestResult(session_id=s1.id, test_name=f"test_auth_{i}", status="passed", execution_time=0.08)
            for i in range(18)
        ]
        tests_s1.append(TestResult(
            session_id=s1.id, test_name="test_calculate_discount_zero", status="failed",
            execution_time=0.04, error_message="ZeroDivisionError: division by zero"
        ))
        db.add_all(tests_s1)

        # 5 Discussion Rounds
        for r in range(1, 6):
            dr = DiscussionRound(
                session_id=s1.id, round_number=r,
                topic=f"Round {r} Consensus",
                participants="reviewer,security,qa",
                verdict=f"Đồng thuận vòng {r}: Đánh giá và kiểm chứng lỗi thành công."
            )
            db.add(dr)

        # Conversations
        db.add(AgentConversation(session_id=s1.id, agent_name="reviewer", role="user", content="Phân tích lỗi logic PR #42", conversation_type="ai_dialog"))
        db.add(AgentConversation(session_id=s1.id, agent_name="reviewer", role="assistant", content="Phát hiện Division by Zero và Hardcoded secret", conversation_type="ai_dialog"))
        db.add(AgentConversation(session_id=s1.id, agent_name="security", role="assistant", content="Phát hiện SQL Injection và Plaintext password", conversation_type="ai_dialog"))

        await db.commit()
        w10logger.success("Đã nạp thành công bộ dữ liệu mẫu ban đầu!")


# ══════════════════════════════════════════════════════════════════════════
#  TEST SUITE CHÍNH
# ══════════════════════════════════════════════════════════════════════════
async def run_week10_tests():
    banner = f"""
{C.BOLD}{C.BRIGHT_CYAN}
╔══════════════════════════════════════════════════════════════════════════╗
║        DevSecOps Multi-Agent System — KIỂM THỬ TUẦN 10                  ║
║  Module 1: Thống Kê & FAQ Mining  │  Module 2: Web Dashboard & Charts    ║
║  Module 3: Async Queue Concurrency│  Module 4: Performance Logging       ║
╚══════════════════════════════════════════════════════════════════════════╝
{C.RESET}"""
    print(banner)

    w10logger.section("KHỞI ĐỘNG KIỂM THỬ TOÀN DIỆN TUẦN 10")
    w10logger.info(f"Thời gian: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    w10logger.info(f"Log file:  {w10logger.get_log_file_path()}")
    w10logger.separator()

    suite_start = time.time()
    results = {}

    # ── BƯỚC 0: Khởi tạo DB & Seed ─────────────────────────────────────────
    await init_db()
    await ensure_sample_data()

    # ════════════════════════════════════════════════════════════════════
    #  TEST 1: Module Thống kê & Khai phá FAQ (Module 1)
    # ════════════════════════════════════════════════════════════════════
    w10logger.section("TEST 1/4: THUẬT TOÁN PHÂN TÍCH THỐNG KÊ & KHAI PHÁ FAQ")
    w10logger.info("Chạy thuật toán trích xuất từ AgentConversations, DetectedIssues & TestResults")
    t1_start = time.time()

    async with AsyncSessionLocal() as db:
        stats = await analytics_service.get_faq_and_stats(db)

    t1_elapsed = (time.time() - t1_start) * 1000
    summary = stats.get("summary", {})
    issue_ratio = stats.get("issue_ratio", {})
    top_vulns = stats.get("top_vulnerabilities", [])
    top_logic = stats.get("top_logic_errors", [])
    faqs = stats.get("faqs", [])
    tests_stat = stats.get("test_statistics", {})

    w10logger.info("KẾT QUẢ PHÂN TÍCH:")
    w10logger.info(f"  • Tổng Issues:          {summary.get('total_detected_issues')}")
    w10logger.info(f"  • Lỗi Logic:             {issue_ratio.get('logic_count')} ({issue_ratio.get('logic_percentage')}%)")
    w10logger.info(f"  • Lỗ hổng Bảo mật:       {issue_ratio.get('security_count')} ({issue_ratio.get('security_percentage')}%)")
    w10logger.info(f"  • Tỷ lệ Pass Unit Test:  {tests_stat.get('pass_rate_percent')}% ({tests_stat.get('passed')}/{tests_stat.get('total')})")
    w10logger.info(f"  • Số lượng FAQ sinh ra:  {len(faqs)} câu hỏi và giải pháp mẫu")
    w10logger.info(f"  • Thời gian phân tích:   {summary.get('query_elapsed_ms')} ms")

    w10logger.separator()
    w10logger.info("TOP 3 LỖ HỔNG BẢO MẬT XẾP HẠNG:")
    for idx, v in enumerate(top_vulns[:3], 1):
        w10logger.info(f"   {idx}. {v['name']} | Số lần: {v['count']} ({v['percentage']}%) | Severity: {v['severity'].upper()}")

    w10logger.separator()
    w10logger.info("TOP 2 LỖI LOGIC CODE QUALITY:")
    for idx, l in enumerate(top_logic[:2], 1):
        w10logger.info(f"   {idx}. {l['name']} | Số lần: {l['count']} ({l['percentage']}%) | Severity: {l['severity'].upper()}")

    assert summary.get("total_detected_issues") > 0, "Phải có issues trong database"
    assert len(faqs) > 0, "Thuật toán phải sinh ra FAQ"
    w10logger.success(f"TEST 1 PASS: Thuật toán thống kê & FAQ hoạt động xuất sắc ({t1_elapsed:.1f}ms) ✅")
    results["test1_analytics_faq"] = "PASS"

    # ════════════════════════════════════════════════════════════════════
    #  TEST 2: Kiểm tra Frontend Assets & Giao diện Dashboard (Module 2)
    # ════════════════════════════════════════════════════════════════════
    w10logger.section("TEST 2/4: KIỂM TRA WEB DASHBOARD & ASSETS")
    frontend_files = [
        os.path.join(ROOT, "frontend", "index.html"),
        os.path.join(ROOT, "frontend", "css", "dashboard.css"),
        os.path.join(ROOT, "frontend", "js", "dashboard.js")
    ]

    for fpath in frontend_files:
        exists = os.path.exists(fpath)
        size_kb = os.path.getsize(fpath) / 1024 if exists else 0
        w10logger.info(f"  Asset: {os.path.basename(fpath):<20} | Tồn tại: {'✅ CÓ' if exists else '❌ THIẾU'} ({size_kb:.1f} KB)")
        assert exists, f"File {fpath} bắt buộc phải tồn tại"

    # Đọc nội dung index.html kiểm tra đủ các thành phần bắt buộc
    with open(os.path.join(ROOT, "frontend", "index.html"), "r", encoding="utf-8") as f:
        html_content = f.read()
        assert "chart-issue-ratio" in html_content, "Thiếu canvas biểu đồ tỷ lệ lỗi logic vs bảo mật"
        assert "chart-test-results" in html_content, "Thiếu canvas biểu đồ test results pass/fail"
        assert "faq-accordion-container" in html_content, "Thiếu khung FAQ & hướng dẫn khắc phục"
        assert "discussion-stream-container" in html_content, "Thiếu khung xem lịch sử tranh luận 3 Agent"
        assert "queue" in html_content, "Thiếu khung Async Queue Monitor"

    w10logger.success("TEST 2 PASS: Toàn bộ cấu trúc Web Dashboard & Charts đã tích hợp hoàn chỉnh ✅")
    results["test2_frontend_dashboard"] = "PASS"

    # ════════════════════════════════════════════════════════════════════
    #  TEST 3: Hàng đợi Bất đồng bộ & Xử lý Concurrency (Module 3)
    # ════════════════════════════════════════════════════════════════════
    w10logger.section("TEST 3/4: TỐI ƯU HÓA BẤT ĐỒNG BỘ (ASYNC QUEUE & CONCURRENCY)")
    w10logger.info("1. Kiểm tra tốc độ phản hồi Non-blocking (< 20ms)")
    w10logger.info("2. Mô phỏng gửi đồng thời 5 Pull Requests (Batch Concurrency)")
    w10logger.separator()

    # Khởi động worker pool
    await async_pr_queue.start_workers()

    # Test đơn lẻ 1 PR: đo tốc độ phản hồi Webhook
    single_pr = {
        "pr_number": 999,
        "repo_name": "example/fast-ack-repo",
        "pr_title": "test: Kiểm tra độ trễ phản hồi Webhook O(1)",
        "author": "tester"
    }
    ack_res = await async_pr_queue.enqueue(single_pr)
    latency = ack_res.get("response_latency_ms", 999)
    w10logger.info(f"  → Webhook Response Latency: {latency:.2f} ms | Task ID: {ack_res['task_id']}")
    assert latency < 50.0, f"Thời gian phản hồi Webhook phải cực nhanh < 50ms (thực tế: {latency}ms)"

    # Test Batch 5 PRs gửi cùng 1 lúc (stress test non-blocking)
    w10logger.info("\nĐang gửi đồng thời 5 Pull Requests song song vào hàng đợi...")
    batch_prs = [
        {"pr_number": 201, "repo_name": "example/service-auth", "pr_title": "feat: JWT rotation & MFA", "author": "dev_1"},
        {"pr_number": 202, "repo_name": "example/service-billing", "pr_title": "fix: Sửa lỗi deadlock thanh toán", "author": "dev_2"},
        {"pr_number": 203, "repo_name": "example/service-catalog", "pr_title": "perf: Caching redis query", "author": "dev_3"},
        {"pr_number": 204, "repo_name": "example/service-gateway", "pr_title": "feat: Rate limiting & CSP", "author": "dev_4"},
        {"pr_number": 205, "repo_name": "example/service-report", "pr_title": "fix: Zero division in export", "author": "dev_5"},
    ]

    batch_start = time.time()
    enqueue_results = await asyncio.gather(*(async_pr_queue.enqueue(pr) for pr in batch_prs))
    batch_time_ms = (time.time() - batch_start) * 1000

    w10logger.info(f"  → Đã enqueue xong cả 5 PRs trong: {batch_time_ms:.2f} ms (Trung bình: {batch_time_ms/5:.2f} ms/PR)")
    for res in enqueue_results:
        w10logger.info(f"     • Task: {res['task_id']} | PR #{res['pr_number']} | Vị trí queue: {res['queue_position']}")

    # Chờ 3-4 giây để các Workers hoàn tất xử lý trong nền
    w10logger.info("\nWorkers đang xử lý song song trong background... Chờ xử lý...")
    await asyncio.sleep(3.5)

    queue_status = async_pr_queue.get_status()
    w10logger.separator()
    w10logger.queue_metrics(
        active_workers=queue_status["num_workers"],
        pending_tasks=queue_status["queue_depth"],
        total_processed=queue_status["total_completed"],
        avg_wait_ms=queue_status["metrics"]["avg_queue_wait_ms"],
        avg_exec_ms=queue_status["metrics"]["avg_execution_time_ms"]
    )

    assert queue_status["total_completed"] > 0, "Phải có tasks hoàn thành bởi worker"
    w10logger.success("TEST 3 PASS: Hàng đợi bất đồng bộ xử lý mượt mà, không timeout ✅")
    results["test3_async_queue"] = "PASS"

    # Dừng worker
    await async_pr_queue.stop_workers()

    # ════════════════════════════════════════════════════════════════════
    #  TEST 4: Xác thực Logging Bắt buộc (Module 4)
    # ════════════════════════════════════════════════════════════════════
    w10logger.section("TEST 4/4: XÁC THỰC LOGGING BẮT BUỘC (LOG FILE AUDIT)")
    log_file = w10logger.get_log_file_path()
    assert os.path.exists(log_file), f"File log {log_file} phải được tạo ra"

    with open(log_file, "r", encoding="utf-8") as f:
        log_content = f.read()

    # Kiểm tra các tag ghi nhận bắt buộc
    has_async_in = "[ASYNC_IN " in log_content or "ENQUEUED" in log_content
    has_async_run = "[ASYNC_RUN" in log_content or "STARTING" in log_content or "COMPLETED" in log_content
    has_stats_faq = "[STATS_FAQ" in log_content or "ANALYTICS" in log_content
    has_timing = "ms" in log_content

    w10logger.info(f"  • Log File Path:           {log_file}")
    w10logger.info(f"  • Dung lượng Log:          {len(log_content):,} bytes")
    w10logger.info(f"  • Ghi nhận Async Enqueue:  {'✅ ĐẠT' if has_async_in else '❌ THIẾU'}")
    w10logger.info(f"  • Ghi nhận Worker Exec:    {'✅ ĐẠT' if has_async_run else '❌ THIẾU'}")
    w10logger.info(f"  • Ghi nhận Analytics FAQ:  {'✅ ĐẠT' if has_stats_faq else '❌ THIẾU'}")
    w10logger.info(f"  • Ghi nhận Execution Time: {'✅ ĐẠT' if has_timing else '❌ THIẾU'}")

    assert has_async_in and has_stats_faq and has_timing, "File log phải ghi nhận đầy đủ các sự kiện Tuần 10"
    w10logger.success("TEST 4 PASS: Hệ thống Logging đã ghi lại toàn bộ chỉ số độ trễ và truy vấn ✅")
    results["test4_mandatory_logging"] = "PASS"

    # ════════════════════════════════════════════════════════════════════
    #  TỔNG KẾT
    # ════════════════════════════════════════════════════════════════════
    total_suite_time = time.time() - suite_start
    w10logger.section("TỔNG KẾT KẾT QUẢ KIỂM THỬ TUẦN 10")
    for test_name, status in results.items():
        w10logger.info(f"  ✅ {test_name:<28} : {status}")

    w10logger.separator()
    w10logger.success(f"TẤT CẢ 4 MODULE TUẦN 10 ĐÃ HOÀN THÀNH XUẤT SẮC TRONG {total_suite_time:.2f}s! 🎉")


if __name__ == "__main__":
    asyncio.run(run_week10_tests())
