"""CRUD Operations - Các thao tác với Database"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, func, desc
from datetime import datetime
from typing import List, Optional
from .models import (
    ReviewSession, Issue, TestResult,
    AgentConversation, Report, FAQEntry
)


# ========== ReviewSession ==========

async def create_session(db: AsyncSession, pr_number: int, pr_title: str,
                          pr_url: str = "", repo_name: str = "", author: str = "") -> ReviewSession:
    """Tạo phiên review mới"""
    session = ReviewSession(
        pr_number=pr_number,
        pr_title=pr_title,
        pr_url=pr_url,
        repo_name=repo_name,
        author=author,
        status="running"
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return session


async def get_session(db: AsyncSession, session_id: int) -> Optional[ReviewSession]:
    """Lấy thông tin session theo ID"""
    result = await db.execute(select(ReviewSession).where(ReviewSession.id == session_id))
    return result.scalar_one_or_none()


async def get_all_sessions(db: AsyncSession, limit: int = 50) -> List[ReviewSession]:
    """Lấy danh sách tất cả sessions (mới nhất trước)"""
    result = await db.execute(
        select(ReviewSession).order_by(desc(ReviewSession.created_at)).limit(limit)
    )
    return result.scalars().all()


async def update_session_status(db: AsyncSession, session_id: int,
                                 status: str, score: float = None):
    """Cập nhật trạng thái session"""
    values = {"status": status}
    if status == "completed":
        values["completed_at"] = datetime.utcnow()
    if score is not None:
        values["overall_score"] = score
    await db.execute(update(ReviewSession).where(ReviewSession.id == session_id).values(**values))
    await db.commit()


# ========== Issues ==========

async def create_issue(db: AsyncSession, session_id: int, issue_data: dict) -> Issue:
    """Lưu một issue được phát hiện"""
    issue = Issue(session_id=session_id, **issue_data)
    db.add(issue)
    await db.commit()
    await db.refresh(issue)
    return issue


async def create_issues_bulk(db: AsyncSession, session_id: int, issues_data: List[dict]):
    """Lưu nhiều issues cùng lúc"""
    issues = [Issue(session_id=session_id, **data) for data in issues_data]
    db.add_all(issues)
    await db.commit()


async def get_session_issues(db: AsyncSession, session_id: int) -> List[Issue]:
    """Lấy tất cả issues của một session"""
    result = await db.execute(select(Issue).where(Issue.session_id == session_id))
    return result.scalars().all()


# ========== TestResults ==========

async def create_test_results_bulk(db: AsyncSession, session_id: int, tests_data: List[dict]):
    """Lưu nhiều test results cùng lúc"""
    tests = [TestResult(session_id=session_id, **data) for data in tests_data]
    db.add_all(tests)
    await db.commit()


async def get_session_tests(db: AsyncSession, session_id: int) -> List[TestResult]:
    """Lấy kết quả tests của một session"""
    result = await db.execute(select(TestResult).where(TestResult.session_id == session_id))
    return result.scalars().all()


# ========== AgentConversation ==========

async def save_conversation(db: AsyncSession, session_id: int,
                             agent_name: str, role: str,
                             content: str, token_count: int = 0):
    """Lưu một tin nhắn trong hội thoại agent"""
    conv = AgentConversation(
        session_id=session_id,
        agent_name=agent_name,
        role=role,
        content=content,
        token_count=token_count
    )
    db.add(conv)
    await db.commit()


async def get_session_conversations(db: AsyncSession, session_id: int) -> List[AgentConversation]:
    """Lấy toàn bộ lịch sử hội thoại của session"""
    result = await db.execute(
        select(AgentConversation)
        .where(AgentConversation.session_id == session_id)
        .order_by(AgentConversation.created_at)
    )
    return result.scalars().all()


# ========== Report ==========

async def create_report(db: AsyncSession, session_id: int, report_data: dict) -> Report:
    """Tạo báo cáo tổng hợp"""
    report = Report(session_id=session_id, **report_data)
    db.add(report)
    await db.commit()
    await db.refresh(report)
    return report


async def get_session_report(db: AsyncSession, session_id: int) -> Optional[Report]:
    """Lấy báo cáo của một session"""
    result = await db.execute(select(Report).where(Report.session_id == session_id))
    return result.scalar_one_or_none()


# ========== FAQ ==========

async def upsert_faq(db: AsyncSession, category: str, question: str,
                      answer: str, related_cwe: str = None,
                      example_bad: str = None, example_good: str = None):
    """Thêm mới hoặc cập nhật FAQ (tăng occurrence_count nếu đã tồn tại)"""
    # Tìm FAQ tương tự
    result = await db.execute(
        select(FAQEntry).where(
            FAQEntry.category == category,
            FAQEntry.question == question
        )
    )
    existing = result.scalar_one_or_none()

    if existing:
        existing.occurrence_count += 1
        existing.last_seen = datetime.utcnow()
    else:
        faq = FAQEntry(
            category=category,
            question=question,
            answer=answer,
            related_cwe=related_cwe,
            example_bad=example_bad,
            example_good=example_good
        )
        db.add(faq)
    await db.commit()


async def get_top_faqs(db: AsyncSession, limit: int = 20) -> List[FAQEntry]:
    """Lấy top FAQ phổ biến nhất"""
    result = await db.execute(
        select(FAQEntry)
        .order_by(desc(FAQEntry.occurrence_count))
        .limit(limit)
    )
    return result.scalars().all()


async def get_faqs_by_category(db: AsyncSession, category: str) -> List[FAQEntry]:
    """Lấy FAQ theo danh mục"""
    result = await db.execute(
        select(FAQEntry)
        .where(FAQEntry.category == category)
        .order_by(desc(FAQEntry.occurrence_count))
    )
    return result.scalars().all()


# ========== Statistics ==========

async def get_statistics(db: AsyncSession) -> dict:
    """Thống kê tổng quan hệ thống"""
    total_sessions = await db.execute(select(func.count(ReviewSession.id)))
    total_issues = await db.execute(select(func.count(Issue.id)))
    total_tests = await db.execute(select(func.count(TestResult.id)))
    passed_tests = await db.execute(
        select(func.count(TestResult.id)).where(TestResult.status == "passed")
    )
    avg_score = await db.execute(
        select(func.avg(ReviewSession.overall_score))
        .where(ReviewSession.status == "completed")
    )

    return {
        "total_sessions": total_sessions.scalar() or 0,
        "total_issues": total_issues.scalar() or 0,
        "total_tests": total_tests.scalar() or 0,
        "passed_tests": passed_tests.scalar() or 0,
        "avg_score": round(avg_score.scalar() or 0, 1),
    }
