"""
REST API Routes - Endpoints cho Web Dashboard
Tuần 5: Thêm endpoints xem pipeline steps, agent conversations, issues by type
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.database import get_db
from sqlalchemy import select
from database import crud
from database.models import Issue, ReviewSession, User
from api.auth_routes import get_current_user_dep

router = APIRouter()


@router.get("/sessions", summary="Lấy danh sách tất cả review sessions")
async def get_sessions(db: AsyncSession = Depends(get_db),
                       current_user: User = Depends(get_current_user_dep)):
    allowed = await crud.allowed_repo_names(db, current_user)
    sessions = await crud.get_all_sessions(db, repo_names=allowed)
    return [
        {
            "id": s.id,
            "pr_number": s.pr_number,
            "pr_title": s.pr_title,
            "pr_url": s.pr_url,
            "repo_name": s.repo_name,
            "author": s.author,
            "status": s.status,
            "overall_score": s.overall_score,
            "created_at": s.created_at.isoformat() if s.created_at else None,
            "completed_at": s.completed_at.isoformat() if s.completed_at else None,
        }
        for s in sessions
    ]


@router.get("/sessions/{session_id}", summary="Chi tiết một session")
async def get_session_detail(session_id: int, db: AsyncSession = Depends(get_db),
                             current_user: User = Depends(get_current_user_dep)):
    session = await crud.get_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if not await crud.can_view_session(db, current_user, session):
        raise HTTPException(status_code=403, detail="Bạn không có quyền truy cập PR này.")

    issues = await crud.get_session_issues(db, session_id)
    tests = await crud.get_session_tests(db, session_id)
    report = await crud.get_session_report(db, session_id)
    conversations = await crud.get_session_conversations(db, session_id)

    return {
        "session": {
            "id": session.id,
            "pr_number": session.pr_number,
            "pr_title": session.pr_title,
            "pr_url": session.pr_url,
            "author": session.author,
            "status": session.status,
            "overall_score": session.overall_score,
            "created_at": session.created_at.isoformat() if session.created_at else None,
        },
        "issues": [
            {
                "id": i.id,
                "issue_type": i.issue_type,
                "severity": i.severity,
                "title": i.title,
                "description": i.description,
                "file_path": i.file_path,
                "line_number": i.line_number,
                "suggestion": i.suggestion,
                "cwe_id": i.cwe_id,
            }
            for i in issues
        ],
        "test_results": [
            {
                "id": t.id,
                "test_name": t.test_name,
                "status": t.status,
                "output": t.output,
                "execution_time": t.execution_time,
            }
            for t in tests
        ],
        "report": {
            "summary": report.summary,
            "full_report": report.full_report,
            "recommendation": report.recommendation,
            "total_issues": report.total_issues,
            "critical_count": report.critical_count,
            "high_count": report.high_count,
            "tests_passed": report.tests_passed,
            "tests_failed": report.tests_failed,
        } if report else None,
        "conversation_count": len(conversations)
    }


@router.get("/faqs", summary="Lấy FAQ phổ biến nhất")
async def get_faqs(limit: int = 20, db: AsyncSession = Depends(get_db)):
    faqs = await crud.get_top_faqs(db, limit)
    return [
        {
            "id": f.id,
            "category": f.category,
            "question": f.question,
            "answer": f.answer,
            "occurrence_count": f.occurrence_count,
            "related_cwe": f.related_cwe,
            "example_bad": f.example_bad,
            "example_good": f.example_good,
            "last_seen": f.last_seen.isoformat() if f.last_seen else None,
        }
        for f in faqs
    ]


@router.get("/faqs/{category}", summary="FAQ theo danh mục")
async def get_faqs_by_category(category: str, db: AsyncSession = Depends(get_db)):
    faqs = await crud.get_faqs_by_category(db, category)
    return [
        {
            "id": f.id,
            "question": f.question,
            "answer": f.answer,
            "occurrence_count": f.occurrence_count,
            "related_cwe": f.related_cwe,
            "example_bad": f.example_bad,
            "example_good": f.example_good,
        }
        for f in faqs
    ]


@router.get("/statistics", summary="Thống kê tổng quan hệ thống")
async def get_statistics(db: AsyncSession = Depends(get_db),
                         current_user: User = Depends(get_current_user_dep)):
    stats = await crud.get_statistics(db, repo_names=await crud.allowed_repo_names(db, current_user))
    return stats


# ==========================================================================
# Tuần 5: Endpoints mới - Pipeline steps & Conversations
# ==========================================================================

@router.get("/sessions/{session_id}/conversations",
            summary="[Tuần 5] Xem lịch sử hội thoại của các Agent")
async def get_session_conversations(session_id: int,
                                     agent: str = Query(None, description="Lọc theo agent: reviewer|security|qa|orchestrator"),
                                     db: AsyncSession = Depends(get_db),
                                     current_user: User = Depends(get_current_user_dep)):
    """
    Xem toàn bộ lịch sử hội thoại (prompts + responses) của từng Agent
    trong một phiên review. Hữu ích để audit và debug.
    """
    session = await crud.get_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if not await crud.can_view_session(db, current_user, session):
        raise HTTPException(status_code=403, detail="Bạn không có quyền truy cập PR này.")

    conversations = await crud.get_session_conversations(db, session_id)

    # Lọc theo agent nếu được chỉ định
    if agent:
        conversations = [c for c in conversations if c.agent_name == agent]

    return {
        "session_id": session_id,
        "pr_title": session.pr_title,
        "total_messages": len(conversations),
        "filter_agent": agent,
        "conversations": [
            {
                "id": c.id,
                "agent_name": c.agent_name,
                "role": c.role,
                "content": c.content[:500] + "..." if len(c.content) > 500 else c.content,
                "content_length": len(c.content),
                "token_count": c.token_count,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in conversations
        ]
    }


@router.get("/sessions/{session_id}/issues",
            summary="[Tuần 5] Xem issues phân loại theo Agent")
async def get_issues_by_type(session_id: int,
                              issue_type: str = Query(None, description="logic|security"),
                              severity: str = Query(None, description="critical|high|medium|low|info"),
                              db: AsyncSession = Depends(get_db),
                              current_user: User = Depends(get_current_user_dep)):
    """
    Xem danh sách issues với filter theo loại (logic/security) và severity.
    Cho phép so sánh kết quả của Agent 1 vs Agent 2.
    """
    session = await crud.get_session(db, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if not await crud.can_view_session(db, current_user, session):
        raise HTTPException(status_code=403, detail="Bạn không có quyền truy cập PR này.")

    issues = await crud.get_session_issues(db, session_id)

    # Apply filters
    if issue_type:
        issues = [i for i in issues if i.issue_type == issue_type]
    if severity:
        issues = [i for i in issues if i.severity == severity]

    # Thống kê nhanh
    all_issues = await crud.get_session_issues(db, session_id)
    logic_count = sum(1 for i in all_issues if i.issue_type == "logic")
    security_count = sum(1 for i in all_issues if i.issue_type == "security")
    severity_breakdown = {}
    for i in all_issues:
        severity_breakdown[i.severity] = severity_breakdown.get(i.severity, 0) + 1

    return {
        "session_id": session_id,
        "pr_title": session.pr_title,
        "filter_type": issue_type,
        "filter_severity": severity,
        "summary": {
            "logic_issues": logic_count,       # Agent 1 tìm thấy
            "security_issues": security_count, # Agent 2 tìm thấy
            "severity_breakdown": severity_breakdown,
        },
        "issues": [
            {
                "id": i.id,
                "agent": "Agent 1 (Reviewer)" if i.issue_type == "logic" else "Agent 2 (Security)",
                "issue_type": i.issue_type,
                "severity": i.severity,
                "title": i.title,
                "description": i.description,
                "file_path": i.file_path,
                "line_number": i.line_number,
                "code_snippet": i.code_snippet,
                "suggestion": i.suggestion,
                "cwe_id": i.cwe_id,
                "created_at": i.created_at.isoformat() if i.created_at else None,
            }
            for i in issues
        ]
    }


@router.get("/pipeline/status",
            summary="[Tuần 5] Trạng thái pipeline - thống kê Agent 1 vs Agent 2")
async def get_pipeline_status(db: AsyncSession = Depends(get_db),
                              current_user: User = Depends(get_current_user_dep)):
    """
    Thống kê hoạt động của Sequential Pipeline:
    - Bao nhiêu PR đã được xử lý
    - Agent 1 và Agent 2 tìm được gì
    - FAQ phổ biến nhất
    """
    allowed = await crud.allowed_repo_names(db, current_user)
    sessions = await crud.get_all_sessions(db, repo_names=allowed)
    stats = await crud.get_statistics(db, repo_names=allowed)
    top_faqs = await crud.get_top_faqs(db, limit=5)

    # Tổng số issues theo loại
    from sqlalchemy import select, func
    from database.models import Issue

    completed = [s for s in sessions if s.status == "completed"]

    return {
        "pipeline_version": "Week 5 - Sequential Pipeline (Agent1 → Agent2)",
        "total_prs_reviewed": stats["total_sessions"],
        "completed_prs": len(completed),
        "average_score": stats["avg_score"],
        "issues_breakdown": {
            "total": stats["total_issues"],
            "note": "Dùng /api/sessions/{id}/issues?issue_type=logic|security để xem chi tiết"
        },
        "top_faqs": [
            {
                "question": f.question,
                "category": f.category,
                "occurrences": f.occurrence_count,
                "related_cwe": f.related_cwe,
            }
            for f in top_faqs
        ],
        "recent_sessions": [
            {
                "id": s.id,
                "pr_number": s.pr_number,
                "pr_title": s.pr_title,
                "status": s.status,
                "score": s.overall_score,
            }
            for s in sessions[:5]
        ]
    }


@router.get("/issues", summary="Lịch sử lỗi của mọi review session (cho trang Lịch sử)")
async def get_all_issues(limit: int = Query(200, ge=1, le=1000), db: AsyncSession = Depends(get_db),
                         current_user: User = Depends(get_current_user_dep)):
    allowed = await crud.allowed_repo_names(db, current_user)
    q = (select(Issue, ReviewSession.repo_name)
         .join(ReviewSession, Issue.session_id == ReviewSession.id)
         .where(Issue.is_false_positive.is_(False)))
    if allowed is not None:
        q = q.where(ReviewSession.repo_name.in_(allowed))
    q = q.order_by(Issue.id.desc()).limit(limit)
    return {"issues": [
        {
            "created_at": i.created_at.isoformat() if i.created_at else "",
            "repository": repo or "",
            "issue_title": i.title,
            "severity": (i.agreed_severity or i.severity or "").upper(),
            "agent": i.source_agents or i.issue_type,
            "status": "Open",
        }
        for i, repo in (await db.execute(q)).all()
    ]}
