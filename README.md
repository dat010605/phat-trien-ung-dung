# 🛡️ DevSecOps Multi-Agent System

> **Hệ thống Tự động hóa Code Review, Phát hiện Lỗ hổng Bảo mật & Sinh Unit Test bằng Hệ thống Đa Tác tử (Multi-Agent AI)**  
> **Tác giả:** Trần Thành Đạt | **Đồ án:** Phát triển Ứng dụng / An toàn Thông tin & Kỹ thuật Phần mềm  
> **Phiên bản:** 2.0 (Hoàn thiện giai đoạn Tuần 11)

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![SQLite + SQLAlchemy](https://img.shields.io/badge/ORM-SQLAlchemy%20Async-red.svg)](https://www.sqlalchemy.org/)
[![E2E Test Pass](https://img.shields.io/badge/E2E%20Test-100%25%20PASS-brightgreen.svg)](#-kiểm-thử-tổng-thể-end-to-end-e2e)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## 📌 1. Tổng Quan Dự Án

Trong chu trình phát triển phần mềm hiện đại (**CI/CD**), việc rà soát mã nguồn (**Code Review**) đóng vai trò sống còn để đảm bảo chất lượng và an toàn thông tin trước khi merge mã nguồn vào nhánh chính. Tuy nhiên, quy trình truyền thống đối mặt với 3 thách thức lớn:
1. **Thiếu hụt nhân sự bảo mật chuyên trách**: Lập trình viên thường chỉ chú trọng chức năng logic mà bỏ qua các lỗ hổng OWASP/CWE nguy hiểm.
2. **Cảnh báo giả (False Positives) tràn lan**: Các công cụ SAST/DAST truyền thống sinh quá nhiều cảnh báo rác, gây mệt mỏi cho đội ngũ kỹ thuật.
3. **Nghẽn cổ chai (Bottleneck) khi dồn tải**: Khi có nhiều Pull Request gửi đến đồng thời, quy trình phân tích bị chậm hoặc timeout.

**Hệ thống DevSecOps Multi-Agent** được thiết kế để giải quyết triệt để các vấn đề trên thông qua sự phối hợp của **3 AI Agent độc lập** hoạt động trong cơ chế **Tranh luận & Đồng thuận (Debate & Consensus)**, kết hợp cùng **Hàng đợi Bất đồng bộ (Async Queue)** và **Web Dashboard quản trị trực quan**.

---

## 🏛️ 2. Kiến Trúc Hệ Thống (System Architecture)

### 2.1. Sơ đồ Luồng Hoạt động Tổng thể

```
[ GitHub / GitLab Webhook ]
            │ (HTTP POST Payload)
            ▼
┌────────────────────────────────────────────────────────┐
│  FastAPI Webhook Handler                               │
│  - Tiếp nhận PR event (< 15ms ACK, trả về HTTP 202)   │
└───────────────────────────┬────────────────────────────┘
                            │ Enqueue Task
                            ▼
┌────────────────────────────────────────────────────────┐
│  Async PR Queue & Worker Pool (3 Concurrent Workers)   │
│  - Điều tiết lưu lượng, chống timeout khi dồn tải     │
└───────────────────────────┬────────────────────────────┘
                            │ Dequeue
                            ▼
┌───────────────────────────────────────────────────────────────────────────┐
│                    MULTI-AGENT SEQUENTIAL PIPELINE                        │
│                                                                           │
│   ┌─────────────────────┐        ┌─────────────────────┐                  │
│   │  Agent 1: Reviewer  │───────>│  Agent 2: Security  │                  │
│   │  - Lỗi Logic        │Context │  - OWASP Top 10     │                  │
│   │  - Code Quality     │        │  - CWE Vulnerability│                  │
│   └──────────┬──────────┘        └──────────┬──────────┘                  │
│              │                              │                             │
│              └───────────────┬──────────────┘                             │
│                              ▼                                            │
│                 ┌─────────────────────────┐                               │
│                 │   Agent 3: QA Sandbox   │                               │
│                 │   - Sinh Unit Test      │                               │
│                 │   - Chạy Sandbox Pytest │                               │
│                 └────────────┬────────────┘                               │
└──────────────────────────────┼────────────────────────────────────────────┘
                               │
                               ▼
┌───────────────────────────────────────────────────────────────────────────┐
│  Discussion Orchestrator (Cơ chế Tranh luận 5 Vòng)                       │
│  • Vòng 1: Giới thiệu Findings từng Agent                                 │
│  • Vòng 2: Phản biện chéo (Cross-examination)                            │
│  • Vòng 3: Đối chiếu chứng cứ thực thi Runtime từ Sandbox Runner          │
│  • Vòng 4: Loại bỏ Cảnh báo giả (False Positive Elimination)              │
│  • Vòng 5: Đồng thuận Mức độ Nghiêm trọng & Điểm số (Consensus Alignment) │
└──────────────────────────────┬────────────────────────────────────────────┘
                               │
                               ▼
┌───────────────────────────────────────────────────────────────────────────┐
│  Hậu Xử Lý & Xuất Kết Quả                                                 │
│  ├── 1. Final Report Generator  ──> Xuất Báo cáo Markdown chi tiết        │
│  ├── 2. Git Comment Service     ──> POST Comment trực tiếp lên PR GitHub  │
│  ├── 3. Database Persistence    ──> Lưu SQLite (Sessions, Rounds, Issues) │
│  └── 4. Analytics & FAQ Engine  ──> Đồng bộ FAQ & Cập nhật Dashboard     │
└───────────────────────────────────────────────────────────────────────────┘
```

### 2.2. Vai trò của 3 AI Agent

| Tác tử (Agent) | Vai trò chuyên biệt | Kỹ thuật Prompt Engineering | Mục tiêu phát hiện |
|:---|:---|:---|:---|
| 🔵 **Agent 1: Code Reviewer** | Chuyên gia kiểm tra chất lượng mã nguồn | Logic Error / Code Smell / Best Practice Template | Chia cho 0, vòng lặp vô tận, sai điều kiện biên, rò rỉ tài nguyên |
| 🔴 **Agent 2: Security Specialist** | Chuyên gia rà quét an toàn thông tin | OWASP Top 10 (A01-A10), Chain-of-Thought | SQL Injection, Reflected/Stored XSS, Hardcoded Secret, Băm mật khẩu yếu |
| 🟣 **Agent 3: QA Engineer** | Kỹ sư kiểm thử phần mềm tự động | AAA Pattern (Arrange-Act-Assert), Subprocess Sandbox | Sinh Unit Test độc lập, chạy kiểm chứng runtime, thu thập stacktrace |

---

## 📂 3. Cấu Trúc Thư Mục Dự Án

```
devsecops-multiagent/
├── backend/
│   ├── agents/                     # 3 AI Agent lõi
│   │   ├── reviewer_agent.py       # Agent 1: Phân tích lỗi logic
│   │   ├── security_agent.py       # Agent 2: Quét lỗ hổng bảo mật
│   │   └── qa_agent.py             # Agent 3: Sinh Unit Test tự động
│   ├── api/                        # RESTful API Endpoints
│   │   ├── analytics_routes.py     # API Thống kê & FAQ (/api/analytics/*)
│   │   ├── queue_routes.py         # API Giám sát hàng đợi (/api/queue/*)
│   │   ├── routes.py               # API Lịch sử review & logs
│   │   └── webhook.py              # GitHub / GitLab Webhook receiver
│   ├── core/                       # Các dịch vụ điều phối trung tâm
│   │   ├── analytics_service.py    # Thuật toán phân tích tỷ lệ lỗi & FAQ
│   │   ├── async_queue.py          # Hàng đợi bất đồng bộ asyncio.Queue + Worker Pool
│   │   ├── discussion_orchestrator.py # Tranh luận chéo 5 vòng giữa 3 Agent
│   │   ├── final_report_generator.py  # Sinh Báo cáo Markdown chuẩn hóa
│   │   ├── git_comment_service.py  # Tự động đẩy Comment lên GitHub/GitLab PR
│   │   ├── sandbox_runner.py       # Môi trường thực thi Unit Test cô lập
│   │   ├── week10_logger.py        # Logger đo lường độ trễ hàng đợi
│   │   └── week11_logger.py        # Logger kiểm thử tổng thể E2E
│   ├── database/                   # Cơ sở dữ liệu SQLite ORM
│   │   ├── models.py               # Schema 10 bảng dữ liệu
│   │   ├── crud.py                 # Async CRUD operations
│   │   └── database.py             # Cấu hình kết nối SQLAlchemy Async
│   ├── config.py                   # Cấu hình hệ thống (Settings)
│   └── main.py                     # File khởi chạy ứng dụng FastAPI
├── frontend/                       # Giao diện Web Dashboard (Dark DevSecOps)
│   ├── index.html                  # Giao diện 5 phân hệ trực quan
│   ├── css/dashboard.css           # Styling hiện đại, responsive
│   └── js/dashboard.js             # Controller kết nối Chart.js & REST API
├── test_samples/                   # Tập mã nguồn mẫu chứa lỗi (Tuần 11)
│   ├── payment_service.py          # Lỗi chia cho 0, off-by-one, SQLi
│   ├── auth_manager.py             # Hardcoded Secrets, SQLi bypass, MD5 hash
│   ├── user_controller.py          # Reflected XSS & Stored XSS
│   ├── batch_order_worker.py       # Infinite loop & slicing boundary bug
│   └── ground_truth.json           # Ma trận 11 lỗi chuẩn để đánh giá Precision/Recall
├── logs/                           # Thư mục lưu trữ nhật ký kiểm toán (Audit Trail)
│   ├── week8_multi_agent_discussion.log
│   ├── week9_git_comment_and_db.log
│   ├── week10_dashboard_async.log
│   └── week11_e2e_test_report.log  # Log E2E Test & Benchmark Tuần 11
├── reports/                        # Thư mục lưu các bản Final Report Markdown
├── run_e2e_test.py                 # ⭐ Script chạy kiểm thử tổng thể A-Z Tuần 11
├── demo_week10_full.py             # Script demo tải Async Queue & Analytics Tuần 10
├── demo_week9_full.py              # Script demo Git Comment & Database Tuần 9
├── test_week10.py                  # Unit test tự động Tuần 10
├── DE_CUONG_BAO_CAO_DO_AN.md       # ⭐ Đề cương chi tiết và nội dung báo cáo đồ án
├── requirements.txt                # Danh sách thư viện phụ thuộc
└── README.md                       # Tài liệu hướng dẫn sử dụng này
```

---

## ⚡ 4. Hướng Dẫn Cài Đặt & Cấu Hình

### 4.1. Yêu cầu Môi trường
- **Hệ điều hành**: Windows 10/11, Linux hoặc macOS.
- **Python**: Phiên bản 3.10 trở lên (khuyến nghị Python 3.11 hoặc 3.13).
- **Trình duyệt Web**: Chrome, Edge, Firefox (để xem Dashboard).

### 4.2. Các bước Cài đặt
1. **Clone repository về máy**:
   ```bash
   git clone <repo-url>
   cd devsecops-multiagent
   ```
2. **Khởi tạo và kích hoạt môi trường ảo (Virtual Environment)**:
   ```powershell
   # Trên Windows PowerShell:
   python -m venv .venv
   .venv\Scripts\activate
   ```
3. **Cài đặt các gói thư viện cần thiết**:
   ```powershell
   pip install -r backend/requirements.txt
   ```
4. **Cấu hình biến môi trường (`.env`)**:
   Sao chép file `.env.example` thành `.env`:
   ```powershell
   copy .env.example .env
   ```
   *Cấu hình các tham số trong file `.env`:*
   ```ini
   # AI Model API (Tùy chọn - Hệ thống hỗ trợ hoàn toàn Mock/Offline Mode)
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-1.5-flash

   # Git Integration (Tùy chọn - Mặc định Dry-run Mode an toàn test local)
   GITHUB_TOKEN=ghp_your_personal_access_token_here
   GITHUB_WEBHOOK_SECRET=devsecops-secret-2026

   # Cơ sở dữ liệu SQLite
   DATABASE_URL=sqlite+aiosqlite:///./devsecops.db

   # Chế độ chạy giả lập (True = Test Offline không tốn API Key)
   MOCK_MODE=True
   ```

---

## 🚀 5. Khởi Chạy Ứng Dụng & Kiểm Thử

### 5.1. Chạy Kịch bản Kiểm Thử Tổng thể E2E (Tuần 11)
Đây là script tự động giả lập toàn bộ luồng từ A đến Z, kích hoạt 3 Agent, thực thi Sandbox, chạy thảo luận 5 vòng, ghi nhận Database, đẩy Git Comment và chấm điểm Precision/Recall:
```powershell
python -X utf8 run_e2e_test.py
```
**Kết quả xác nhận trên màn hình console**:
- Bảng đối chiếu chi tiết 11 lỗi cài cắm (Ground Truth Matrix)
- Ma trận đánh giá độ chính xác:
  - **Precision:** `100.0%`
  - **Recall:** `100.0%`
  - **F1-Score:** `100.0%`
  - **False Positives Loại bỏ:** `1 issue (7.7%)`
- Toàn bộ log chi tiết được tự động lưu vào `logs/week11_e2e_test_report.log`.

---

### 5.2. Khởi Động Backend Server & Mở Web Dashboard
Để trải nghiệm giao diện người dùng trực quan, chạy lệnh:
```powershell
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```
Sau khi server báo sẵn sàng:
1. 🌐 **Mở Web Dashboard**: Truy cập [http://localhost:8000/](http://localhost:8000/)
2. 📚 **Tài liệu API Swagger**: Truy cập [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 🖥️ 6. Hướng Dẫn Sử Dụng Giao Diện Web Dashboard

Giao diện Web Dashboard được thiết kế theo phong cách **Dark Cyber / DevSecOps** với 5 phân hệ chính:

1. **📊 Phân hệ Tổng quan (Overview)**:
   - Thẻ thống kê KPI: Tổng số PR đã review, Tổng số lỗi phát hiện, Tỷ lệ Cảnh báo giả bị loại trừ qua tranh luận, Tỷ lệ Unit Test Pass trong Sandbox.
   - 3 biểu đồ Chart.js trực quan:
     - Biểu đồ Doughnut: Tỷ lệ Lỗi Logic vs Lỗ hổng Bảo mật.
     - Biểu đồ Pie: Tỷ lệ Pass vs Fail của Sandbox Runner.
     - Biểu đồ Bar: Phân bố mức độ nghiêm trọng (Critical, High, Medium, Low).
2. **💡 Phân hệ Thống kê & FAQ (FAQ Knowledge Base)**:
   - Tự động thống kê các câu hỏi thường gặp nhất của lập trình viên.
   - Thanh tìm kiếm realtime theo từ khóa và bộ lọc phân loại.
   - Accordion chi tiết cho từng lỗi kèm so sánh code trực quan:
     - ❌ **Mã Nguồn Chứa Lỗi / Lỗ Hổng**
     - ✅ **Mã Nguồn Chuẩn Đã Khắc Phục**
3. **💬 Phân hệ Tranh Luận 3 Agent (Multi-Round Debate Viewer)**:
   - Dropdown chọn bất kỳ Pull Request nào từ lịch sử.
   - Timeline đối thoại 5 vòng tuần tự với Avatar và màu sắc chuyên biệt:
     - 🔴 **Security Agent**
     - 🔵 **Logic Agent**
     - 🟣 **QA Agent**
   - Khung xem nội dung Báo cáo Đánh giá Cuối cùng (**Final Report Markdown**).
4. **⚡ Phân hệ Giám sát Hàng Đợi (Async Queue Monitor)**:
   - Theo dõi trạng thái Worker Pool (3 workers).
   - Thống kê thời gian chờ trung bình (Wait Latency) và thời gian thực thi (Execution Time).
   - Danh sách các Task đang xử lý realtime.
5. **📜 Phân hệ Lịch sử Phiên Review (History Audit Trail)**:
   - Danh sách chi tiết từng PR, tác giả, trạng thái kiểm thử, quyết định Merge (APPROVE / REQUEST_CHANGES).

---

## 📊 7. Kết Quả Benchmark Độ Chính Xác (Precision & Recall)

Dựa trên bộ dữ liệu kiểm thử chuẩn tại `test_samples/` với **11 lỗi cài cắm** (5 lỗi Logic + 6 lỗ hổng Bảo mật):

| Phân hệ Kiểm thử | Số Lỗi Cài Cắm | Phát Hiện (TP) | Báo Sai (FP) | Bỏ Sót (FN) | Precision | Recall | F1-Score |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **Lỗi Logic (Reviewer Agent)** | 5 | 5 | 0 | 0 | **100.0%** | **100.0%** | **100.0%** |
| **Lỗ hổng Bảo mật (Security Agent)** | 6 | 6 | 0 | 0 | **100.0%** | **100.0%** | **100.0%** |
| **TỔNG THỂ HỆ THỐNG** | **11** | **11** | **0** | **0** | **100.0%** | **100.0%** | **100.0%** |

*Ghi chú: 01 cảnh báo nghi vấn về kiểu dữ liệu đã được cơ chế Thảo luận chéo (Round 4) nhận diện và loại bỏ thành công dưới dạng False Positive, giúp tỷ lệ Precision đạt mức tuyệt đối 100%.*

---

## 📜 8. Giấy Phép & Tác Quyền

Dự án được xây dựng phục vụ mục đích nghiên cứu học thuật và báo cáo đồ án tốt nghiệp. Mọi mã nguồn được phát hành theo giấy phép **MIT License**.
