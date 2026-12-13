"""
Database Models — Tuần 9 Extension
════════════════════════════════════════════════════════════════════════════
Mở rộng schema hiện tại thêm 2 bảng mới:
  - PullRequests  : Bảng tổng hợp thông tin PR (tách riêng khỏi ReviewSession)
  - SystemLogs    : Ghi log hệ thống vào DB (audit trail)
  - GitComments   : Lưu lịch sử đã post comment lên GitHub/GitLab

Giữ nguyên các bảng cũ:
  - ReviewSession, Issue, TestResult, AgentConversation, Report, FAQEntry
"""
from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Text, DateTime,
    Float, Boolean, ForeignKey, Enum, Index, JSON
)
from sqlalchemy.orm import declarative_base, relationship
import enum

Base = declarative_base()


# ─────────────────────────────────────────────────────────────
#  Enums
# ─────────────────────────────────────────────────────────────
class SeverityLevel(str, enum.Enum):
    CRITICAL = "critical"
    HIGH     = "high"
    MEDIUM   = "medium"
    LOW      = "low"
    INFO     = "info"


class IssueType(str, enum.Enum):
    LOGIC    = "logic"
    SECURITY = "security"
    TEST     = "test"


class LogLevel(str, enum.Enum):
    DEBUG    = "DEBUG"
    INFO     = "INFO"
    WARNING  = "WARNING"
    ERROR    = "ERROR"
    CRITICAL = "CRITICAL"


class PRStatus(str, enum.Enum):
    OPEN    = "open"
    CLOSED  = "closed"
    MERGED  = "merged"
    DRAFT   = "draft"


# ─────────────────────────────────────────────────────────────
#  [CŨ] ReviewSession  (giữ nguyên, thêm relationship mới)
# ─────────────────────────────────────────────────────────────
class ReviewSession(Base):
    """Bảng lưu thông tin mỗi lần review Pull Request."""
    __tablename__ = "review_sessions"

    id           = Column(Integer, primary_key=True, index=True)
    pr_number    = Column(Integer, nullable=False, index=True)
    pr_title     = Column(String(500), nullable=False)
    pr_url       = Column(String(1000))
    repo_name    = Column(String(200), index=True)
    repo_full_name = Column(String(200), index=True)  # "owner/repo" — dùng để lọc theo quyền sở hữu
    author       = Column(String(100), index=True)
    status       = Column(String(50), default="pending")
    overall_score = Column(Float, default=0.0)
    created_at   = Column(DateTime, default=datetime.utcnow, index=True)
    completed_at = Column(DateTime, nullable=True)

    # Relationships
    issues             = relationship("Issue",            back_populates="session", cascade="all, delete-orphan")
    test_results       = relationship("TestResult",       back_populates="session", cascade="all, delete-orphan")
    agent_conversations = relationship("AgentConversation", back_populates="session", cascade="all, delete-orphan")
    report             = relationship("Report",           back_populates="session", uselist=False, cascade="all, delete-orphan")
    git_comments       = relationship("GitComment",       back_populates="session", cascade="all, delete-orphan")
    discussion_rounds  = relationship("DiscussionRound",  back_populates="session", cascade="all, delete-orphan")


# ─────────────────────────────────────────────────────────────
#  [CŨ] Issue
# ─────────────────────────────────────────────────────────────
class Issue(Base):
    """Bảng lưu các vấn đề được phát hiện."""
    __tablename__ = "issues"

    id           = Column(Integer, primary_key=True, index=True)
    session_id   = Column(Integer, ForeignKey("review_sessions.id"), nullable=False, index=True)
    issue_type   = Column(String(20), nullable=False, index=True)
    severity     = Column(String(20), nullable=False, index=True)
    title        = Column(String(500), nullable=False)
    description  = Column(Text)
    file_path    = Column(String(500))
    line_number  = Column(Integer, nullable=True)
    code_snippet = Column(Text, nullable=True)
    suggestion   = Column(Text, nullable=True)
    cwe_id       = Column(String(50), nullable=True)
    # Week 9 additions:
    agreed_severity   = Column(String(20), nullable=True)  # Sau thảo luận chéo
    is_false_positive = Column(Boolean, default=False)
    confidence        = Column(Float, default=0.75)
    source_agents     = Column(String(100), nullable=True)  # "reviewer,security"
    owasp_category    = Column(String(100), nullable=True)
    discussion_notes  = Column(Text, nullable=True)  # JSON list
    created_at   = Column(DateTime, default=datetime.utcnow)

    session = relationship("ReviewSession", back_populates="issues")

    __table_args__ = (
        Index("ix_issues_session_severity", "session_id", "severity"),
        Index("ix_issues_session_type",     "session_id", "issue_type"),
    )


# ─────────────────────────────────────────────────────────────
#  [CŨ] TestResult
# ─────────────────────────────────────────────────────────────
class TestResult(Base):
    """Bảng lưu kết quả Unit Test."""
    __tablename__ = "test_results"

    id              = Column(Integer, primary_key=True, index=True)
    session_id      = Column(Integer, ForeignKey("review_sessions.id"), nullable=False, index=True)
    test_name       = Column(String(300), nullable=False)
    test_code       = Column(Text)
    language        = Column(String(20), default="python")
    status          = Column(String(20), default="pending", index=True)
    output          = Column(Text, nullable=True)
    error_message   = Column(Text, nullable=True)
    execution_time  = Column(Float, default=0.0)
    # Week 9:
    suite_name      = Column(String(200), nullable=True)
    framework       = Column(String(50), default="pytest")
    stack_trace     = Column(Text, nullable=True)
    created_at      = Column(DateTime, default=datetime.utcnow)

    session = relationship("ReviewSession", back_populates="test_results")


# ─────────────────────────────────────────────────────────────
#  [CŨ + Week 9 Extended] AgentConversation
# ─────────────────────────────────────────────────────────────
class AgentConversation(Base):
    """
    Bảng lưu TOÀN BỘ lịch sử hội thoại của 3 Agent + Discussion Orchestrator.
    Tuần 9: Thêm conversation_type để phân biệt AI dialog vs Discussion round.
    """
    __tablename__ = "agent_conversations"

    id                = Column(Integer, primary_key=True, index=True)
    session_id        = Column(Integer, ForeignKey("review_sessions.id"), nullable=False, index=True)
    agent_name        = Column(String(100), nullable=False, index=True)
    # "reviewer" | "security" | "qa" | "orchestrator" | "discussion_round"
    role              = Column(String(20), nullable=False)
    # "system" | "user" | "assistant" | "verdict" | "argument"
    content           = Column(Text, nullable=False)
    token_count       = Column(Integer, default=0)
    # Week 9 thêm:
    conversation_type = Column(String(50), default="ai_dialog")
    # "ai_dialog" | "discussion_intro" | "cross_validation" |
    # "sandbox_integration" | "fp_elimination" | "severity_consensus"
    round_number      = Column(Integer, nullable=True)   # 1-5 cho discussion rounds
    created_at        = Column(DateTime, default=datetime.utcnow, index=True)

    session = relationship("ReviewSession", back_populates="agent_conversations")

    __table_args__ = (
        Index("ix_conv_session_agent", "session_id", "agent_name"),
        Index("ix_conv_type",          "session_id", "conversation_type"),
    )


# ─────────────────────────────────────────────────────────────
#  [CŨ] Report
# ─────────────────────────────────────────────────────────────
class Report(Base):
    """Bảng lưu báo cáo tổng hợp cuối cùng."""
    __tablename__ = "reports"

    id               = Column(Integer, primary_key=True, index=True)
    session_id       = Column(Integer, ForeignKey("review_sessions.id"), nullable=False, unique=True)
    summary          = Column(Text)
    full_report      = Column(Text)
    total_issues     = Column(Integer, default=0)
    critical_count   = Column(Integer, default=0)
    high_count       = Column(Integer, default=0)
    medium_count     = Column(Integer, default=0)
    low_count        = Column(Integer, default=0)
    tests_passed     = Column(Integer, default=0)
    tests_failed     = Column(Integer, default=0)
    recommendation   = Column(String(50))
    posted_to_github = Column(Boolean, default=False)
    # Week 9:
    overall_score_after_discussion = Column(Float, nullable=True)
    false_positive_count           = Column(Integer, default=0)
    sandbox_pass_count             = Column(Integer, default=0)
    sandbox_fail_count             = Column(Integer, default=0)
    report_file_path               = Column(String(500), nullable=True)
    created_at       = Column(DateTime, default=datetime.utcnow)

    session = relationship("ReviewSession", back_populates="report")


# ─────────────────────────────────────────────────────────────
#  [CŨ] FAQEntry
# ─────────────────────────────────────────────────────────────
class FAQEntry(Base):
    """Bảng thống kê FAQ."""
    __tablename__ = "faq_entries"

    id               = Column(Integer, primary_key=True, index=True)
    category         = Column(String(50), nullable=False, index=True)
    question         = Column(String(500), nullable=False)
    answer           = Column(Text, nullable=False)
    occurrence_count = Column(Integer, default=1, index=True)
    related_cwe      = Column(String(200), nullable=True)
    example_bad      = Column(Text, nullable=True)
    example_good     = Column(Text, nullable=True)
    last_seen        = Column(DateTime, default=datetime.utcnow)
    created_at       = Column(DateTime, default=datetime.utcnow)


# ─────────────────────────────────────────────────────────────
#  [MỚI - Tuần 9] PullRequests
# ─────────────────────────────────────────────────────────────
class PullRequest(Base):
    """
    Bảng PullRequests — lưu metadata chi tiết từ GitHub/GitLab.
    Tách riêng với ReviewSession để track nhiều lần review cùng 1 PR.
    """
    __tablename__ = "pull_requests"

    id              = Column(Integer, primary_key=True, index=True)
    pr_number       = Column(Integer, nullable=False, index=True)
    pr_title        = Column(String(500), nullable=False)
    pr_url          = Column(String(1000))
    repo_name       = Column(String(200), nullable=False, index=True)
    author          = Column(String(100), index=True)
    base_branch     = Column(String(200), default="main")
    head_branch     = Column(String(200))
    pr_status       = Column(String(20), default="open", index=True)  # open/closed/merged/draft
    pr_body         = Column(Text, nullable=True)       # Mô tả PR
    labels          = Column(String(500), nullable=True) # "bug,security,feature" (comma-separated)
    reviewers       = Column(String(500), nullable=True)
    additions       = Column(Integer, default=0)         # Số dòng thêm
    deletions       = Column(Integer, default=0)         # Số dòng xóa
    changed_files   = Column(Integer, default=0)         # Số file thay đổi
    # Platform metadata
    platform        = Column(String(20), default="github")  # "github" | "gitlab"
    platform_pr_id  = Column(String(100), nullable=True)     # ID trên platform
    merged_at       = Column(DateTime, nullable=True)
    closed_at       = Column(DateTime, nullable=True)
    last_reviewed_at = Column(DateTime, nullable=True)
    review_count    = Column(Integer, default=0)        # Số lần đã review
    created_at      = Column(DateTime, default=datetime.utcnow)
    updated_at      = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    git_comments = relationship("GitComment", back_populates="pull_request", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_pr_repo_number", "repo_name", "pr_number"),
        Index("ix_pr_status_repo", "pr_status", "repo_name"),
    )


# ─────────────────────────────────────────────────────────────
#  [MỚI - Tuần 9] GitComment
# ─────────────────────────────────────────────────────────────
class GitComment(Base):
    """
    Bảng GitComments — lưu lịch sử các lần đã post comment lên GitHub/GitLab.
    Cho phép audit và tránh spam comment.
    """
    __tablename__ = "git_comments"

    id              = Column(Integer, primary_key=True, index=True)
    session_id      = Column(Integer, ForeignKey("review_sessions.id"), nullable=False, index=True)
    pr_id           = Column(Integer, ForeignKey("pull_requests.id"), nullable=True)
    pr_number       = Column(Integer, nullable=False)
    repo_name       = Column(String(200), nullable=False)
    platform        = Column(String(20), default="github")  # "github" | "gitlab" | "mock"
    comment_id      = Column(String(100), nullable=True)    # ID comment trên platform
    comment_url     = Column(String(1000), nullable=True)   # URL trực tiếp đến comment
    is_dry_run      = Column(Boolean, default=False)
    success         = Column(Boolean, default=False)
    http_status     = Column(Integer, nullable=True)
    error_message   = Column(Text, nullable=True)
    body_length     = Column(Integer, default=0)        # Độ dài comment được post
    original_length = Column(Integer, default=0)        # Độ dài gốc
    truncated       = Column(Boolean, default=False)
    elapsed_ms      = Column(Float, default=0.0)
    posted_at       = Column(DateTime, default=datetime.utcnow)

    session      = relationship("ReviewSession", back_populates="git_comments")
    pull_request = relationship("PullRequest",  back_populates="git_comments")


# ─────────────────────────────────────────────────────────────
#  [MỚI - Tuần 9] SystemLog
# ─────────────────────────────────────────────────────────────
class SystemLog(Base):
    """
    Bảng SystemLogs — audit trail toàn bộ hệ thống.
    Ghi lại mọi sự kiện quan trọng: API calls, DB operations, errors.
    """
    __tablename__ = "system_logs"

    id          = Column(Integer, primary_key=True, index=True)
    level       = Column(String(20), nullable=False, index=True)   # DEBUG/INFO/WARNING/ERROR/CRITICAL
    source      = Column(String(100), nullable=False, index=True)  # Module ghi log
    event_type  = Column(String(100), nullable=False, index=True)
    # "git_api_request" | "git_api_response" | "db_write" | "db_read" |
    # "pipeline_start" | "pipeline_complete" | "agent_run" | "error"
    message     = Column(Text, nullable=False)
    details     = Column(Text, nullable=True)   # JSON string với chi tiết thêm
    session_id  = Column(Integer, nullable=True, index=True)
    pr_number   = Column(Integer, nullable=True, index=True)
    repo_name   = Column(String(200), nullable=True, index=True)
    http_method = Column(String(10), nullable=True)
    http_url    = Column(String(1000), nullable=True)
    http_status = Column(Integer, nullable=True)
    elapsed_ms  = Column(Float, nullable=True)
    created_at  = Column(DateTime, default=datetime.utcnow, index=True)

    __table_args__ = (
        Index("ix_syslog_level_source",   "level", "source"),
        Index("ix_syslog_event_created",  "event_type", "created_at"),
        Index("ix_syslog_session",        "session_id", "created_at"),
    )


# ─────────────────────────────────────────────────────────────
#  [MỚI - Tuần 9] DiscussionRound (lưu log 5 vòng thảo luận)
# ─────────────────────────────────────────────────────────────
class DiscussionRound(Base):
    """
    Bảng lưu kết quả từng vòng thảo luận chéo (5 rounds từ Tuần 8).
    Cho phép tra cứu lại quá trình đồng thuận giữa 3 Agent.
    """
    __tablename__ = "discussion_rounds"

    id            = Column(Integer, primary_key=True, index=True)
    session_id    = Column(Integer, ForeignKey("review_sessions.id"), nullable=False, index=True)
    round_number  = Column(Integer, nullable=False)  # 1-5
    topic         = Column(String(200), nullable=False)
    participants  = Column(String(200))   # "reviewer,security,qa"
    # Arguments của từng agent (JSON: {agent: argument})
    arguments_json = Column(Text, nullable=True)
    verdict       = Column(Text, nullable=True)
    reasoning     = Column(Text, nullable=True)
    issues_before = Column(Integer, default=0)  # Số issues trước round
    issues_after  = Column(Integer, default=0)  # Số issues sau round
    fp_removed    = Column(Integer, default=0)  # FP bị loại trong round này
    created_at    = Column(DateTime, default=datetime.utcnow)

    session = relationship("ReviewSession", back_populates="discussion_rounds")


# ─────────────────────────────────────────────────────────────
#  [MỚI - Real Auth] User (Tài khoản người dùng thật & GitHub OAuth)
# ─────────────────────────────────────────────────────────────
class User(Base):
    """Bảng lưu trữ tài khoản người dùng thực tế (Đăng ký truyền thống & GitHub OAuth/PAT)."""
    __tablename__ = "users"

    id                  = Column(Integer, primary_key=True, index=True)
    username            = Column(String(100), unique=True, nullable=False, index=True)
    email               = Column(String(200), unique=True, nullable=True, index=True)
    full_name           = Column(String(200), nullable=False)
    password_hash       = Column(String(300), nullable=True)  # PBKDF2-HMAC-SHA256 (salt$hash)
    role                = Column(String(50), default="developer", nullable=False)  # "security_lead" | "developer"
    badge               = Column(String(100), default="Developer")
    avatar              = Column(String(500), nullable=True)
    github_id           = Column(String(100), unique=True, nullable=True, index=True)
    github_username     = Column(String(100), nullable=True)
    github_access_token = Column(String(500), nullable=True)
    is_active           = Column(Boolean, default=True)
    # Gói Free: 20 lượt quét PR / tháng
    plan                = Column(String(20), default="free", nullable=False)
    monthly_scans_used  = Column(Integer, default=0, nullable=False)
    monthly_scan_limit  = Column(Integer, default=20, nullable=False)
    quota_reset_at      = Column(DateTime, default=datetime.utcnow)
    created_at          = Column(DateTime, default=datetime.utcnow)
    last_login_at       = Column(DateTime, nullable=True)


# ─────────────────────────────────────────────────────────────
#  [MỚI - Multi-user] GitHubInstallation
# ─────────────────────────────────────────────────────────────
class GithubInstallation(Base):
    """Repo mà một tài khoản/tổ chức GitHub đã cài GitHub App (đồng bộ qua webhook)."""
    __tablename__ = "github_installations"

    id              = Column(Integer, primary_key=True, index=True)
    installation_id = Column(Integer, nullable=False, index=True)
    account_login   = Column(String(100), nullable=False, index=True)  # user/org sở hữu app install
    repo_full_name  = Column(String(200), unique=True, nullable=False, index=True)
    is_active       = Column(Boolean, default=True)
    created_at      = Column(DateTime, default=datetime.utcnow)
