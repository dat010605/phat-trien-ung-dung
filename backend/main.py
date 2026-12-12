"""
Main FastAPI Application - Entry point của hệ thống
"""
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import settings
from database.database import init_db
from api.routes import router as api_router
from api.webhook import webhook_router
from api.history_routes import history_router, logs_router, git_router  # Tuần 9
from api.analytics_routes import analytics_router                       # Tuần 10
from api.queue_routes import queue_router                               # Tuần 10
from api.auth_routes import auth_router, get_current_user_dep                                 # Auth & RBAC
from api.settings_routes import settings_router                         # Settings & Repos
from api.chat_routes import chat_router                                 # Interactive AI Chat
from core.async_queue import async_pr_queue                             # Tuần 10
from core.week10_logger import w10logger                                # Tuần 10

# ===== Khởi tạo FastAPI app =====
app = FastAPI(
    title="🤖 DevSecOps Multi-Agent System",
    description="Hệ thống tự động hóa Code Review và kiểm thử bảo mật bằng Multi-Agent AI",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# ===== CORS - Cho phép frontend truy cập API =====
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",")],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

# ===== Đăng ký routes =====
_auth = [Depends(get_current_user_dep)]  # mọi router dữ liệu đều bắt buộc đăng nhập
app.include_router(api_router,     prefix="/api",     tags=["API"], dependencies=_auth)
app.include_router(webhook_router,                    tags=["Webhooks"])
# ── Tuần 9: History + Logs + Git Comment ──
app.include_router(history_router,                   tags=["History — Tuần 9"], dependencies=_auth)
app.include_router(logs_router,                      tags=["SystemLogs — Tuần 9"], dependencies=_auth)
app.include_router(git_router,                       tags=["GitComment — Tuần 9"], dependencies=_auth)
# ── Tuần 10: Analytics FAQ + Async Queue ──
app.include_router(analytics_router,                 tags=["Analytics & FAQ — Tuần 10"], dependencies=_auth)
app.include_router(queue_router,                     tags=["Async Queue — Tuần 10"], dependencies=_auth)
# ── Quản lý Phân quyền, Cấu hình & Interactive Chat ──
app.include_router(auth_router,                      tags=["Authentication & RBAC"])
app.include_router(settings_router,                  tags=["Settings & Repositories"], dependencies=_auth)
app.include_router(chat_router,                      tags=["Interactive AI Chat"], dependencies=_auth)

# ===== Serve static files (Frontend Dashboard) =====
frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
if os.path.exists(frontend_path):
    app.mount("/static", StaticFiles(directory=frontend_path), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_dashboard():
        return FileResponse(os.path.join(frontend_path, "index.html"))


# ===== Events =====
@app.on_event("startup")
async def startup_event():
    """Khởi tạo database khi server start"""
    print("\n🚀 DevSecOps Multi-Agent System đang khởi động...")
    print(f"   📡 Mode: {'🧪 MOCK' if settings.MOCK_MODE else '🔗 PRODUCTION'}")
    print(f"   🤖 AI Model: {settings.GEMINI_MODEL}")
    await init_db()
    # Kích hoạt worker pool của Async Queue
    await async_pr_queue.start_workers()
    print(f"   🌐 Server: http://{settings.HOST}:{settings.PORT}")
    print(f"   📚 API Docs: http://localhost:{settings.PORT}/docs")
    print(f"   🧪 Test review: POST http://localhost:{settings.PORT}/review/mock")
    print(f"   📋 History API: GET  http://localhost:{settings.PORT}/api/history/prs")
    print(f"   📊 Logs API:    GET  http://localhost:{settings.PORT}/api/logs")
    print(f"   💬 Git Comment: POST http://localhost:{settings.PORT}/api/git/post-comment")
    print(f"   📈 Analytics FAQ: GET http://localhost:{settings.PORT}/api/analytics/faq-and-stats")
    print(f"   ⚡ Async Queue:   GET http://localhost:{settings.PORT}/api/queue/status\n")


@app.on_event("shutdown")
async def shutdown_event():
    """Dọn dẹp và dừng worker khi tắt server"""
    print("🛑 Đang dừng Async Workers...")
    await async_pr_queue.stop_workers()


@app.get("/health", tags=["System"])
@app.get("/api/health", tags=["System"])
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "mock_mode": settings.MOCK_MODE,
        "ai_model": settings.GEMINI_MODEL
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
