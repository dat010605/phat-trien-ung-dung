# -*- coding: utf-8 -*-
"""
Queue Management REST API Routes — Tuần 10
════════════════════════════════════════════════════════════════════════════════
Endpoints quản lý và giám sát Hàng đợi Bất đồng bộ (Async Queue):
- GET  /api/queue/status       → Thông số sức khỏe hàng đợi, số worker, tốc độ xử lý
- GET  /api/queue/tasks        → Danh sách tasks gần đây kèm metrics thời gian
- GET  /api/queue/task/{id}    → Chi tiết trạng thái của 1 task
- POST /api/queue/enqueue      → Gửi PR mới vào hàng đợi
- POST /api/queue/batch-mock   → Gửi đồng thời một cụm 3-5 PRs để kiểm thử stress
"""
import sys
import os
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, HTTPException, Query, Body
from pydantic import BaseModel

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.async_queue import async_pr_queue
from core.week10_logger import w10logger

queue_router = APIRouter(prefix="/api/queue", tags=["Async Queue — Tuần 10"])


class EnqueueRequest(BaseModel):
    pr_number: int
    repo_name: str
    pr_title: str
    author: Optional[str] = "developer"
    code_diff: Optional[str] = ""
    platform: Optional[str] = "github"


@queue_router.get(
    "/status",
    summary="[W10] Kiểm tra tình trạng hàng đợi bất đồng bộ",
    description="Xem số lượng worker đang chạy, số PR đang xử lý, độ trễ trung bình."
)
async def get_queue_status():
    return async_pr_queue.get_status()


@queue_router.get(
    "/tasks",
    summary="[W10] Danh sách các tác vụ trong hàng đợi gần đây",
    description="Xem trạng thái (queued/processing/completed) và metrics thời gian chờ/thực thi."
)
async def get_queue_tasks(limit: int = Query(20, ge=1, le=100)):
    return async_pr_queue.get_recent_tasks(limit=limit)


@queue_router.get(
    "/task/{task_id}",
    summary="[W10] Chi tiết tiến độ của một task theo ID"
)
async def get_task_detail(task_id: str):
    task = async_pr_queue.get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy task {task_id}")
    return task


@queue_router.post(
    "/enqueue",
    status_code=202,
    summary="[W10] Đẩy Pull Request vào hàng đợi bất đồng bộ",
    description="Nhận việc và phản hồi ngay trong < 20ms mà không làm nghẽn tiến trình."
)
async def enqueue_pr(request: EnqueueRequest):
    result = await async_pr_queue.enqueue(
        pr_data=request.model_dump(),
        code_diff=request.code_diff
    )
    return result


@queue_router.post(
    "/batch-mock",
    status_code=202,
    summary="[W10] Mô phỏng gửi đồng thời cụm nhiều PRs (Stress Test Async Queue)",
    description="Gửi 3 đến 5 Pull Request cùng lúc để chứng minh hệ thống xử lý mượt mà không timeout."
)
async def batch_mock_enqueue(count: int = Query(3, ge=1, le=10)):
    w10logger.section(f"MÔ PHỎNG GỬI ĐỒNG THỜI {count} PULL REQUESTS VÀO ASYNC QUEUE")
    results = []

    mock_prs = [
        {"pr_number": 101, "repo_name": "example/auth-service", "pr_title": "feat: OAuth2 Google Sign-In & Session Handling", "author": "dev_alex"},
        {"pr_number": 102, "repo_name": "example/payment-gateway", "pr_title": "fix: Sửa lỗi làm tròn số tiền và deadlock thanh toán", "author": "dev_quang"},
        {"pr_number": 103, "repo_name": "example/order-processing", "pr_title": "perf: Tối ưu bulk insert cơ sở dữ liệu và xử lý timeout", "author": "dev_mai"},
        {"pr_number": 104, "repo_name": "example/frontend-web", "pr_title": "feat: Tích hợp bảo vệ Content-Security-Policy và XSS sanitizer", "author": "dev_hoang"},
        {"pr_number": 105, "repo_name": "example/analytics-engine", "pr_title": "fix: Xử lý ngoại lệ ZeroDivisionError trong báo cáo KPI", "author": "dev_linh"},
    ]

    for i in range(min(count, len(mock_prs))):
        pr = mock_prs[i]
        res = await async_pr_queue.enqueue(pr, code_diff="")
        results.append(res)

    w10logger.success(f"Đã enqueue thành công {len(results)} PRs song song trong chớp mắt!")
    return {
        "status": "success",
        "message": f"Đã tiếp nhận {len(results)} Pull Requests vào hàng đợi bất đồng bộ thành công!",
        "enqueued_tasks": results
    }

