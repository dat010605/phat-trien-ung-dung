"""
Database connection và khởi tạo hỗ trợ PostgreSQL & các hệ quản trị SQL trên VPS / Local
Chuẩn hóa theo kiến trúc bất đồng bộ (Asyncpg + SQLAlchemy 2.0)
"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy import create_engine, text
from .models import Base
import sys
import os

# Thêm thư mục cha vào path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import settings


def get_database_urls():
    """
    Xác định URL cho Async Engine và Sync Engine (DDL).
    Tự động chuẩn hóa khi deploy lên VPS Linux (PostgreSQL chuẩn số 1 cho FastAPI/DevSecOps).
    """
    raw_url = os.getenv("DATABASE_URL", getattr(settings, "DATABASE_URL", "")).strip()
    
    # 1. Cấu hình PostgreSQL (Chuẩn VPS Linux)
    if raw_url.startswith("postgresql://") or raw_url.startswith("postgres://"):
        base = raw_url.replace("postgres://", "postgresql://")
        async_url = base.replace("postgresql://", "postgresql+asyncpg://")
        sync_url = base.replace("postgresql://", "postgresql+psycopg2://")
        return async_url, sync_url
    
    if "postgresql+asyncpg://" in raw_url:
        sync_url = raw_url.replace("postgresql+asyncpg://", "postgresql+psycopg2://")
        return raw_url, sync_url

    # 2. Cấu hình MySQL
    if raw_url.startswith("mysql://") or "mysql+aiomysql://" in raw_url:
        base = raw_url.replace("mysql://", "mysql+aiomysql://")
        sync_url = raw_url.replace("mysql+aiomysql://", "mysql+pymysql://")
        return base, sync_url

    # 3a. SQLite do người dùng chỉ định (vd. volume Docker /app/data) thì phải tôn trọng đường dẫn
    if raw_url.startswith("sqlite"):
        return raw_url, raw_url.replace("sqlite+aiosqlite", "sqlite", 1)

    # 3b. Fallback SQLite cục bộ nếu chưa set biến môi trường PostgreSQL
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root_dir = os.path.dirname(backend_dir)
    db_file = os.path.join(root_dir, "devsecops.db")
    return f"sqlite+aiosqlite:///{db_file}", f"sqlite:///{db_file}"


async_db_url, sync_db_url = get_database_urls()

# Tạo engine bất đồng bộ kèm cơ chế kiểm tra kết nối (pre-ping) chống rớt mạng trên VPS
engine = create_async_engine(
    async_db_url,
    echo=False,
    future=True,
    pool_pre_ping=True
)

# Session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


def _ensure_columns(sync_engine, sync_url: str):
    """
    create_all() không thêm cột vào bảng đã tồn tại. Thêm tối thiểu các cột
    multi-user cho DB đang chạy trên VPS; lỗi "column exists" được bỏ qua.
    """
    ts = "TIMESTAMP" if "postgres" in sync_url else "DATETIME"
    ddl = [
        "ALTER TABLE users ADD COLUMN plan VARCHAR(20) DEFAULT 'free'",
        "ALTER TABLE users ADD COLUMN monthly_scans_used INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN monthly_scan_limit INTEGER DEFAULT 20",
        f"ALTER TABLE users ADD COLUMN quota_reset_at {ts}",
        "ALTER TABLE review_sessions ADD COLUMN repo_full_name VARCHAR(200)",
    ]
    with sync_engine.connect() as conn:
        for stmt in ddl:
            try:
                conn.execute(text(stmt))
                conn.commit()
            except Exception:
                conn.rollback()  # PostgreSQL abort transaction khi lỗi; SQLite bỏ qua
        try:
            conn.execute(text(
                "UPDATE review_sessions SET repo_full_name = repo_name "
                "WHERE repo_full_name IS NULL"
            ))
            conn.commit()
        except Exception:
            conn.rollback()


async def init_db():
    """Khởi tạo database, tạo tất cả bảng an toàn không deadlock DDL"""
    try:
        sync_engine = create_engine(sync_db_url, pool_pre_ping=True)
        Base.metadata.create_all(sync_engine)
        _ensure_columns(sync_engine, sync_db_url)
        sync_engine.dispose()
        db_type = "PostgreSQL (VPS Production)" if "postgres" in sync_db_url else "Database"
        print(f"✅ {db_type} đã được kết nối và tạo bảng thành công!")
    except Exception as e:
        print(f"⚠️ Cảnh báo khởi tạo database: {e}")


async def get_db():
    """Dependency để lấy database session"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
