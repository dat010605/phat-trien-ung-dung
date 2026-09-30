"""
Main FastAPI Application - Entry point của hệ thống
"""
from fastapi import FastAPI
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
    allow_origins=["*"],  # Trong production: chỉ định domain cụ thể
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===== Đăng ký routes =====
app.include_router(api_router, prefix="/api", tags=["API"])
app.include_router(webhook_router, tags=["Webhooks"])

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
    print(f"   🌐 Server: http://{settings.HOST}:{settings.PORT}")
    print(f"   📚 API Docs: http://localhost:{settings.PORT}/docs")
    print(f"   🧪 Test review: POST http://localhost:{settings.PORT}/review/mock\n")


@app.get("/health", tags=["System"])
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
