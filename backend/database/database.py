"""Database connection và khởi tạo"""
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from .models import Base
import sys
import os

# Thêm thư mục cha vào path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import settings

# Tạo engine bất đồng bộ
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    future=True,
)

# Session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def init_db():
    """Khởi tạo database, tạo tất cả bảng"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("✅ Database đã được khởi tạo thành công!")


async def get_db():
    """Dependency để lấy database session"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
