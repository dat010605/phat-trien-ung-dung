# 🤖 DevSecOps Multi-Agent System

> **Hệ thống tự động hóa Code Review và kiểm thử bảo mật bằng Multi-Agent AI**  
> Tác giả: **Trần Thành Đạt** | Môn: Phát triển ứng dụng

---

## 📋 Mô tả dự án

DevSecOps Multi-Agent System là một hệ thống sử dụng **3 AI Agent** chạy song song để tự động phân tích Pull Request trên GitHub, phát hiện lỗi code và lỗ hổng bảo mật, đồng thời sinh Unit Test tự động.

### Kiến trúc tổng quan

```
GitHub PR → Webhook → Orchestrator → [Agent 1 | Agent 2 | Agent 3] (song song)
                                            ↓
                                     Report Generator → Comment PR + Web Dashboard
```

---

## 🤖 Ba AI Agent

| Agent | Vai trò | Model | Kịch bản ngữ cảnh |
|-------|---------|-------|-------------------|
| **Agent 1 — Code Reviewer** | Phân tích lỗi logic, code smell, best practice | Gemini Flash | Logic Error / Code Smell / Performance |
| **Agent 2 — Security Specialist** | Quét OWASP Top 10, CWE vulnerabilities | Gemini Flash | OWASP A01-A10, Chain-of-thought analysis |
| **Agent 3 — QA Engineer** | Tự động sinh Unit Test Python/NodeJS | Gemini Flash | AAA Pattern, pytest + Jest |

---

## 📁 Cấu trúc thư mục

```
devsecops-multiagent/
├── backend/
│   ├── agents/
│   │   ├── reviewer_agent.py     # Agent 1: Code Review
│   │   ├── security_agent.py     # Agent 2: Security Scan
│   │   └── qa_agent.py           # Agent 3: QA / Unit Test
│   ├── api/
│   │   ├── routes.py             # REST API endpoints
│   │   └── webhook.py            # GitHub webhook handler
│   ├── core/
│   │   ├── prompts.py            # ⭐ Prompt Engineering (Tuần 4)
│   │   ├── orchestrator.py       # Điều phối 3 agent song song
│   │   ├── report_generator.py   # Sinh báo cáo Markdown
│   │   └── mock_data.py          # Dữ liệu giả lập để test
│   ├── database/
│   │   ├── models.py             # SQLAlchemy ORM models
│   │   ├── crud.py               # Database operations
│   │   └── database.py           # DB connection & init
│   ├── main.py                   # FastAPI app entry point
│   ├── config.py                 # Cấu hình hệ thống
│   ├── verify_setup.py           # Kiểm tra môi trường
│   └── requirements.txt          # Python dependencies
├── frontend/
│   ├── index.html                # Web Dashboard
│   ├── css/dashboard.css         # Giao diện
│   └── js/dashboard.js           # Logic frontend
├── docs/
│   └── architecture.html         # ⭐ Bản vẽ kiến trúc (Tuần 4)
├── tests/
│   └── test_agents.py            # Unit tests
├── setup.bat                     # ⭐ Script setup môi trường (Tuần 4)
├── .env.example                  # Template cấu hình
└── README.md
```

---

## ⚡ Cài đặt nhanh

### Yêu cầu
- Python 3.11+
- Node.js 18+ *(tùy chọn — cho NodeJS test runner)*
- Git

### Bước 1: Clone và setup
```bash
git clone <repo-url>
cd devsecops-multiagent

# Windows: Chạy script tự động
setup.bat

# Hoặc thủ công:
python -m venv .venv
.venv\Scripts\activate
pip install -r backend/requirements.txt
```

### Bước 2: Cấu hình
```bash
cp .env.example .env
# Mở .env và điền:
# GEMINI_API_KEY=your_key_here
# GITHUB_TOKEN=your_token_here
# GITHUB_REPO=username/repo-name
```

### Bước 3: Kiểm tra môi trường
```bash
python backend/verify_setup.py
```

### Bước 4: Chạy server
```bash
python backend/main.py
```

Truy cập:
- **Dashboard**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs
- **Kiến trúc**: mở file `docs/architecture.html`

---

## 🧪 Test nhanh (không cần GitHub)

```bash
# Chạy mock review với dữ liệu giả lập
curl -X POST http://localhost:8000/review/mock

# Xem kết quả
curl http://localhost:8000/api/sessions
curl http://localhost:8000/api/statistics
```

---

## 🔗 Tích hợp GitHub Webhook

1. Vào repo GitHub → **Settings** → **Webhooks** → **Add webhook**
2. Payload URL: `https://your-domain.com/webhook/github`
3. Content type: `application/json`
4. Secret: giá trị trong `GITHUB_WEBHOOK_SECRET` (.env)
5. Events: chọn **Pull requests**
6. Đổi `MOCK_MODE=false` trong `.env`

---

## 📊 API Endpoints

| Method | Endpoint | Mô tả |
|--------|----------|-------|
| `POST` | `/webhook/github` | Nhận GitHub webhook |
| `POST` | `/review/mock` | Chạy review với mock data |
| `GET` | `/api/sessions` | Danh sách review sessions |
| `GET` | `/api/sessions/{id}` | Chi tiết session + issues + tests |
| `GET` | `/api/statistics` | Thống kê tổng quan |
| `GET` | `/api/faqs` | FAQ & Knowledge Base |
| `GET` | `/health` | Health check |
| `GET` | `/docs` | Swagger UI |

---

## 🧠 Prompt Engineering (Tuần 4)

Tất cả System Prompts được quản lý tập trung tại [`backend/core/prompts.py`](backend/core/prompts.py):

### Agent 2 — Security (đã tinh chỉnh)
- ✅ OWASP Top 10 2021 đầy đủ (A01–A10)
- ✅ Chain-of-thought: phân tích luồng dữ liệu user input → SQL/shell/HTML/file
- ✅ Pattern phát hiện cụ thể cho mỗi loại vulnerability
- ✅ Attack scenario thực tế
- ✅ Fix suggestion kèm code mẫu an toàn
- ✅ CWE FAQ Knowledge Base (8 entries)

### Agent 3 — QA (đã phát triển)
- ✅ AAA Pattern: Arrange-Act-Assert
- ✅ 3 loại test: Happy Path + Edge Case + Error Case
- ✅ Python: pytest + unittest.mock + @parametrize
- ✅ NodeJS: Jest + jest.fn() + async/await
- ✅ Auto-detect ngôn ngữ trong code diff
- ✅ Sandbox execution (subprocess + tempfile)

---

## 📈 Tiến độ thực hiện

| STT | Nội dung | Thời gian | Trạng thái |
|-----|----------|-----------|-----------|
| 01 | Nghiên cứu Multi-Agent, GitHub/GitLab API, DevSecOps | 2 tuần | ✅ Hoàn thành |
| 02 | Thiết kế kiến trúc + Prompt Engineering | 2 tuần | ✅ Hoàn thành (Tuần 4) |
| 03 | Lập trình API + Agent 1 (Reviewer) + Agent 2 (Security) | 3 tuần | 🔄 Tiếp theo |
| 04 | Agent 3 (QA) + lưu trữ hội thoại + thống kê | 3 tuần | ⏳ Chờ |
| 05 | Kiểm thử tổng thể + báo cáo | 2 tuần | ⏳ Chờ |
