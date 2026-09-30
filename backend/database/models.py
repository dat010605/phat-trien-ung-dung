"""Database Models - Định nghĩa cấu trúc bảng dữ liệu"""
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Text, DateTime,
    Float, Boolean, ForeignKey, Enum
)
from sqlalchemy.orm import declarative_base, relationship
import enum

Base = declarative_base()


class SeverityLevel(str, enum.Enum):
    """Mức độ nghiêm trọng của lỗi"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class IssueType(str, enum.Enum):
    """Loại lỗi"""
    LOGIC = "logic"          # Lỗi logic (Agent 1)
    SECURITY = "security"    # Lỗi bảo mật (Agent 2)
    TEST = "test"            # Kết quả test (Agent 3)


class ReviewSession(Base):
    """
    Bảng lưu thông tin mỗi lần review Pull Request
    """
    __tablename__ = "review_sessions"

    id = Column(Integer, primary_key=True, index=True)
    pr_number = Column(Integer, nullable=False)
    pr_title = Column(String(500), nullable=False)
    pr_url = Column(String(1000))
    repo_name = Column(String(200))
    author = Column(String(100))
    status = Column(String(50), default="pending")  # pending/running/completed/failed
    overall_score = Column(Float, default=0.0)  # Điểm tổng hợp 0-100
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    # Quan hệ
    issues = relationship("Issue", back_populates="session", cascade="all, delete-orphan")
    test_results = relationship("TestResult", back_populates="session", cascade="all, delete-orphan")
    agent_conversations = relationship("AgentConversation", back_populates="session", cascade="all, delete-orphan")
    report = relationship("Report", back_populates="session", uselist=False, cascade="all, delete-orphan")


class Issue(Base):
    """
    Bảng lưu các vấn đề được phát hiện (logic errors + security vulnerabilities)
    """
    __tablename__ = "issues"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("review_sessions.id"), nullable=False)
    issue_type = Column(String(20), nullable=False)      # logic / security
    severity = Column(String(20), nullable=False)        # critical/high/medium/low/info
    title = Column(String(500), nullable=False)
    description = Column(Text)
    file_path = Column(String(500))
    line_number = Column(Integer, nullable=True)
    code_snippet = Column(Text, nullable=True)
    suggestion = Column(Text, nullable=True)             # Gợi ý sửa lỗi
    cwe_id = Column(String(50), nullable=True)           # CWE identifier (bảo mật)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("ReviewSession", back_populates="issues")


class TestResult(Base):
    """
    Bảng lưu kết quả Unit Test do Agent 3 tạo và chạy
    """
    __tablename__ = "test_results"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("review_sessions.id"), nullable=False)
    test_name = Column(String(300), nullable=False)
    test_code = Column(Text)                     # Code test được sinh ra
    language = Column(String(20), default="python")
    status = Column(String(20), default="pending")  # passed/failed/error/skipped
    output = Column(Text, nullable=True)         # Output khi chạy test
    error_message = Column(Text, nullable=True)
    execution_time = Column(Float, default=0.0)  # Thời gian chạy (giây)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("ReviewSession", back_populates="test_results")


class AgentConversation(Base):
    """
    Bảng lưu lịch sử hội thoại của các Agent (transparency & audit)
    """
    __tablename__ = "agent_conversations"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("review_sessions.id"), nullable=False)
    agent_name = Column(String(100), nullable=False)  # reviewer/security/qa/orchestrator
    role = Column(String(20), nullable=False)          # system/user/assistant
    content = Column(Text, nullable=False)
    token_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("ReviewSession", back_populates="agent_conversations")


class Report(Base):
    """
    Bảng lưu báo cáo tổng hợp cuối cùng
    """
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("review_sessions.id"), nullable=False, unique=True)
    summary = Column(Text)               # Tóm tắt ngắn
    full_report = Column(Text)           # Báo cáo đầy đủ (Markdown)
    total_issues = Column(Integer, default=0)
    critical_count = Column(Integer, default=0)
    high_count = Column(Integer, default=0)
    medium_count = Column(Integer, default=0)
    low_count = Column(Integer, default=0)
    tests_passed = Column(Integer, default=0)
    tests_failed = Column(Integer, default=0)
    recommendation = Column(String(50))  # APPROVE / REQUEST_CHANGES / NEEDS_WORK
    posted_to_github = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("ReviewSession", back_populates="report")


class FAQEntry(Base):
    """
    Bảng thống kê FAQ - các lỗi/câu hỏi phổ biến
    """
    __tablename__ = "faq_entries"

    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(50), nullable=False)    # security/logic/testing
    question = Column(String(500), nullable=False)   # Câu hỏi/vấn đề
    answer = Column(Text, nullable=False)            # Giải thích + hướng dẫn
    occurrence_count = Column(Integer, default=1)    # Số lần xuất hiện
    related_cwe = Column(String(200), nullable=True) # Liên quan CWE nào
    example_bad = Column(Text, nullable=True)        # Ví dụ code sai
    example_good = Column(Text, nullable=True)       # Ví dụ code đúng
    last_seen = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
