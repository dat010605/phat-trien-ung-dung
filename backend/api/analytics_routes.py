# -*- coding: utf-8 -*-
"""
Analytics REST API Routes — Tuần 10
════════════════════════════════════════════════════════════════════════════════
Cung cấp các API phục vụ Dashboard:
- GET  /api/analytics/faq-and-stats  → Thống kê tỷ lệ lỗi, Top lỗ hổng & FAQ
- POST /api/analytics/rebuild-faq    → Cập nhật lại kho tri thức FAQ
"""
import sys
import os
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.database import get_db
from database import crud
from database.models import User
from api.auth_routes import get_current_user_dep
from core.analytics_service import analytics_service
from core.week10_logger import w10logger

analytics_router = APIRouter(prefix="/api/analytics", tags=["Analytics & FAQ — Tuần 10"])


@analytics_router.get(
    "/faq-and-stats",
    summary="[W10] Thống kê tỷ lệ lỗi, xếp hạng lỗ hổng và danh sách FAQ",
    description="Phân tích dữ liệu từ AgentConversations, DetectedIssues, TestResults; trả về bảng thống kê và FAQ giải pháp."
)
async def get_faq_and_stats(
    repo: Optional[str] = Query(None, description="Lọc theo tên repository (vd: example/myapp)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    w10logger.info(f"API CALL: GET /api/analytics/faq-and-stats | repo={repo or 'ALL'}")
    allowed = await crud.allowed_repo_names(db, current_user)
    if repo and allowed is not None and repo not in allowed:
        raise HTTPException(status_code=403, detail="Bạn không có quyền truy cập repository này.")
    data = await analytics_service.get_faq_and_stats(db, repo_name=repo, repo_names=allowed)
    return data


@analytics_router.post(
    "/rebuild-faq",
    summary="[W10] Tái lập và đồng bộ kho tri thức FAQ",
    description="Khai phá lại toàn bộ câu hỏi và lỗi lặp lại từ database để cập nhật FAQ mới nhất."
)
async def rebuild_faq(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    w10logger.info("API CALL: POST /api/analytics/rebuild-faq")
    allowed = await crud.allowed_repo_names(db, current_user)
    data = await analytics_service.get_faq_and_stats(db, repo_names=allowed)
    return {
        "status": "success",
        "message": "Đã tái lập và đồng bộ thành công kho tri thức FAQ!",
        "faq_count": len(data.get("faqs", [])),
        "total_issues_analyzed": data.get("summary", {}).get("total_detected_issues", 0)
    }

