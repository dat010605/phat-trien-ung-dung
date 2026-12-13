# -*- coding: utf-8 -*-
"""
Asynchronous Queue & Worker Pool — Tuần 10
════════════════════════════════════════════════════════════════════════════════
Tối ưu hóa bất đồng bộ cho Webhook nhận Pull Request:
- Sử dụng asyncio.Queue và Worker Consumer Pool (3 concurrent workers mặc định)
- Phản hồi HTTP 202 Accepted ngay lập tức (< 20ms) khi nhận webhook
  → Ngăn chặn hoàn toàn nghẽn hàng đợi hoặc HTTP Timeout từ GitHub/GitLab
- Worker Pool tự động lấy task từ queue, phân tích Multi-Agent, đo lường:
  * Queue Wait Time (thời gian nằm chờ trong hàng đợi)
  * Execution Time (thời gian phân tích 3 Agent + Thảo luận chéo)
  * Total Response Latency (Tổng thời gian xử lý)
- Ghi log chi tiết vào file logs/week10_dashboard_async.log và terminal
"""
import asyncio
import time
import uuid
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field, asdict
from datetime import datetime

from core.week10_logger import w10logger
from database.database import AsyncSessionLocal
from database import crud


@dataclass
class QueueTask:
    task_id: str
    pr_number: int
    repo_name: str
    pr_title: str
    author: str
    code_diff: str
    platform: str = "github"
    status: str = "queued"          # "queued" | "processing" | "completed" | "failed"
    installation_id: Optional[int] = None
    enqueued_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    worker_id: Optional[str] = None
    session_id: Optional[int] = None
    queue_wait_ms: float = 0.0
    execution_time_ms: float = 0.0
    total_latency_ms: float = 0.0
    result_summary: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None


class AsyncPRQueue:
    """
    Hàng đợi bất đồng bộ quản lý các Pull Request review jobs.
    Hỗ trợ xử lý song song với số lượng worker cấu hình được.
    """

    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, num_workers: int = 3):
        if self._initialized:
            return
        self._initialized = True

        self.num_workers = num_workers
        self.queue: asyncio.Queue = asyncio.Queue()
        self.tasks: Dict[str, QueueTask] = {}
        self.workers: List[asyncio.Task] = []
        self.is_running = False

        # Thống kê hiệu năng
        self.total_enqueued = 0
        self.total_completed = 0
        self.total_failed = 0
        self.total_wait_time_ms = 0.0
        self.total_exec_time_ms = 0.0

        w10logger.info(f"AsyncPRQueue khởi tạo với {self.num_workers} Concurrent Workers")

    async def start_workers(self):
        """Khởi động các worker consumer background tasks."""
        if self.is_running:
            return

        self.is_running = True
        self.workers = []
        for i in range(1, self.num_workers + 1):
            worker_id = f"Worker-{i}"
            worker_task = asyncio.create_task(self._worker_loop(worker_id))
            self.workers.append(worker_task)
            w10logger.debug(f"  ⚡ {worker_id} đã sẵn sàng tiếp nhận jobs")

        w10logger.success(f"Đã kích hoạt thành công {len(self.workers)} Async Workers trong nền!")

    async def stop_workers(self):
        """Dừng tất cả worker khi tắt ứng dụng."""
        self.is_running = False
        for worker in self.workers:
            worker.cancel()
        w10logger.info("Đã dừng toàn bộ Async Queue Workers")

    async def enqueue(self, pr_data: Dict[str, Any], code_diff: str = "") -> Dict[str, Any]:
        """
        Đưa Pull Request vào hàng đợi trong O(1) thời gian (< 20ms).
        Trả về metadata task cho client ngay lập tức.
        """
        ack_start = time.time()
        task_id = f"task-{uuid.uuid4().hex[:8]}"

        pr_number = pr_data.get("pr_number") or pr_data.get("number") or 0
        repo_name = pr_data.get("repo_name") or pr_data.get("repo") or "unknown/repo"
        pr_title = pr_data.get("pr_title") or pr_data.get("title") or f"PR #{pr_number}"
        author = pr_data.get("author") or "developer"
        platform = pr_data.get("platform") or "github"

        task = QueueTask(
            task_id=task_id,
            pr_number=pr_number,
            repo_name=repo_name,
            pr_title=pr_title,
            author=author,
            code_diff=code_diff,
            platform=platform,
            installation_id=pr_data.get("installation_id"),
            status="queued"
        )

        self.tasks[task_id] = task
        await self.queue.put(task)
        self.total_enqueued += 1

        queue_size = self.queue.qsize()
        ack_time_ms = (time.time() - ack_start) * 1000

        # Ước lượng thời gian chờ (dựa vào số job phía trước và trung bình xử lý)
        avg_exec = (self.total_exec_time_ms / self.total_completed) if self.total_completed > 0 else 1500.0
        est_wait_sec = round((queue_size * (avg_exec / 1000.0)) / max(self.num_workers, 1), 2)

        # Log bắt buộc về thời gian enqueue
        w10logger.queue_enqueue(
            task_id=task_id,
            pr_number=pr_number,
            repo_name=repo_name,
            queue_size=queue_size,
            response_ms=ack_time_ms
        )

        # Đảm bảo workers đang chạy
        if not self.is_running or not self.workers:
            await self.start_workers()

        return {
            "status": "queued",
            "task_id": task_id,
            "pr_number": pr_number,
            "repo_name": repo_name,
            "queue_position": queue_size,
            "estimated_wait_seconds": est_wait_sec,
            "response_latency_ms": round(ack_time_ms, 2),
            "enqueued_at": datetime.fromtimestamp(task.enqueued_at).isoformat()
        }

    async def _worker_loop(self, worker_id: str):
        """Vòng lặp consumer của từng worker."""
        while self.is_running:
            try:
                # Chờ lấy task từ hàng đợi
                task: QueueTask = await self.queue.get()
                now = time.time()
                task.started_at = now
                task.worker_id = worker_id
                task.status = "processing"
                task.queue_wait_ms = (now - task.enqueued_at) * 1000
                self.total_wait_time_ms += task.queue_wait_ms

                w10logger.queue_exec_start(
                    worker_id=worker_id,
                    task_id=task.task_id,
                    pr_number=task.pr_number,
                    wait_time_ms=task.queue_wait_ms
                )

                # Thực thi Multi-Agent Review Pipeline
                exec_start = time.time()
                await self._process_pr_task(task)
                exec_end = time.time()

                task.completed_at = exec_end
                task.execution_time_ms = (exec_end - exec_start) * 1000
                task.total_latency_ms = (exec_end - task.enqueued_at) * 1000
                task.status = "completed"

                self.total_completed += 1
                self.total_exec_time_ms += task.execution_time_ms

                w10logger.queue_exec_complete(
                    worker_id=worker_id,
                    task_id=task.task_id,
                    pr_number=task.pr_number,
                    exec_time_ms=task.execution_time_ms,
                    total_time_ms=task.total_latency_ms,
                    status="SUCCESS"
                )

                # Đánh dấu hoàn tất task trong queue
                self.queue.task_done()

            except asyncio.CancelledError:
                break
            except Exception as e:
                if 'task' in locals() and task:
                    task.status = "failed"
                    task.error_message = str(e)
                    self.total_failed += 1
                    w10logger.error(f"Worker [{worker_id}] GẶP LỖI khi xử lý {task.task_id}: {e}")
                    self.queue.task_done()
                await asyncio.sleep(0.5)

    async def _process_pr_task(self, task: QueueTask):
        """Chạy quy trình phân tích đầy đủ và lưu Database."""
        from core.mock_data import MOCK_PULL_REQUEST, MOCK_CODE_DIFF
        from core.pipeline import SequentialPipeline, AgentContext
        from core.discussion_orchestrator import DiscussionOrchestrator
        from core.final_report_generator import FinalReportGenerator
        from core.week9_pipeline_integration import Week9PipelineIntegration
        from config import settings

        # Chuẩn bị context
        code_diff = task.code_diff or ""

        async with AsyncSessionLocal() as db:
            # 1. Tạo session
            db_session = await crud.create_session(
                db,
                pr_number=task.pr_number,
                pr_title=task.pr_title,
                pr_url=f"https://github.com/{task.repo_name}/pull/{task.pr_number}",
                repo_name=task.repo_name,
                author=task.author
            )
            task.session_id = db_session.id

            context = AgentContext(
                pr_number=task.pr_number,
                pr_title=task.pr_title,
                pr_author=task.author,
                pr_url=f"https://github.com/{task.repo_name}/pull/{task.pr_number}",
                pr_repo=task.repo_name,
                code_diff=code_diff,
                session_id=db_session.id
            )

            # 2. Chạy 3 Agent & Thảo luận
            if settings.MOCK_MODE or not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY == "your_gemini_api_key_here":
                # Mock analysis (chạy offline tốc độ cao ~150ms)
                await asyncio.sleep(0.15)
                pipeline_result = {
                    "reviewer": {
                        "prompt_summary": f"Reviewer phân tích PR #{task.pr_number}: {task.pr_title}",
                        "code_quality_score": 75,
                        "summary": "Phân tích logic hoàn tất. Phát hiện một số cải tiến cần thiết.",
                        "issues": [
                            {
                                "issue_type": "logic",
                                "severity": "medium",
                                "title": f"Thiếu validation dữ liệu đầu vào trong PR #{task.pr_number}",
                                "description": "Cần kiểm tra miền giá trị tham số trước khi xử lý nghiệp vụ.",
                                "file_path": "src/controllers/handler.py",
                                "line_number": 42,
                                "suggestion": "Thêm kiểm tra if not param: raise ValueError(...)",
                                "confidence": 0.85
                            }
                        ]
                    },
                    "security": {
                        "prompt_summary": f"Security Agent quét PR #{task.pr_number}",
                        "security_score": 80,
                        "risk_level": "medium",
                        "vulnerabilities": [
                            {
                                "issue_type": "security",
                                "severity": "high",
                                "title": f"Xác thực Token hoặc CORS chưa chặt chẽ trong PR #{task.pr_number}",
                                "description": "Phát hiện cấu hình có thể bị tấn công nếu không có anti-CSRF token bảo vệ.",
                                "file_path": "src/routes/api.py",
                                "line_number": 88,
                                "cwe_id": "CWE-352",
                                "owasp_category": "A01:2021",
                                "fix_recommendation": "Kích hoạt Anti-CSRF token và cấu hình SameSite cookie.",
                                "confidence": 0.90
                            }
                        ]
                    },
                    "qa": {
                        "prompt_summary": "QA Agent sinh và chạy test",
                        "tests_passed": 12,
                        "tests_failed": 0,
                        "test_coverage": 84.5,
                        "test_results": [
                            {"test_name": f"test_pr_{task.pr_number}_case_1", "status": "passed", "execution_time": 0.05},
                            {"test_name": f"test_pr_{task.pr_number}_case_2", "status": "passed", "execution_time": 0.04}
                        ]
                    },
                    "discussion": {
                        "rounds": [
                            {
                                "round_number": 1,
                                "topic": "Introduction & Initial Findings",
                                "participants": ["reviewer", "security", "qa"],
                                "arguments": {"reviewer": "Phát hiện 1 lỗi logic.", "security": "Phát hiện 1 lỗ hổng bảo mật.", "qa": "12 tests passed."},
                                "verdict": "Tổng hợp findings từ 3 agent."
                            },
                            {
                                "round_number": 2,
                                "topic": "Cross-Agent Validation",
                                "participants": ["reviewer", "security", "qa"],
                                "arguments": {"reviewer": "Issue validation đầu vào trùng với Security Agent.", "security": "Lỗ hổng xác thực có backing từ Reviewer.", "qa": "Không có test failure đối nghịch."},
                                "verdict": "2/2 issues được xác nhận đa-agent."
                            },
                            {
                                "round_number": 3,
                                "topic": "Sandbox Execution Integration",
                                "participants": ["reviewer", "security", "qa"],
                                "arguments": {"reviewer": "Sandbox results xác nhận issue logic.", "security": "Không có test fail chỉ ra code path lỗ hổng.", "qa": "12 passed, 0 failed. Pass rate 100%."},
                                "verdict": "Sandbox chạy 1 suite: 12 test passed, 0 failed, 0 errors."
                            },
                            {
                                "round_number": 4,
                                "topic": "False Positive Elimination",
                                "participants": ["reviewer", "security", "qa"],
                                "arguments": {"reviewer": "Đồng ý loại 0 false positives.", "security": "Xác nhận việc loại FP.", "qa": "Test results không contradict các issue xác nhận."},
                                "verdict": "Loại bỏ 0 false positives. Còn lại 2 issues xác nhận."
                            },
                            {
                                "round_number": 5,
                                "topic": "Severity Consensus",
                                "participants": ["reviewer", "security", "qa"],
                                "arguments": {"reviewer": "Đồng thuận medium.", "security": "Đồng thuận high.", "qa": "Tests passed."},
                                "verdict": "Đạt được sự đồng thuận giữa 3 Agent."
                            }
                        ],
                        "confirmed_issues": [
                            {"title": f"Xác thực Token hoặc CORS chưa chặt chẽ trong PR #{task.pr_number}", "agreed_severity": "high"},
                            {"title": f"Thiếu validation dữ liệu đầu vào trong PR #{task.pr_number}", "agreed_severity": "medium"}
                        ]
                    },
                    "final_report": f"# 🤖 DevSecOps Multi-Agent Report\\n\\n> **PR #{task.pr_number}**: {task.pr_title}\\n> **Score**: 78/100 | **Recommendation**: APPROVE WITH SUGGESTIONS"
                }
            else:
                # Production Live Pipeline
                if not task.code_diff or not task.code_diff.strip():
                    # Diff rỗng → lấy lại từ GitHub bằng installation token (fallback GITHUB_TOKEN)
                    task.code_diff = await self._fetch_code_diff(task)
                    code_diff = task.code_diff
                    w10logger.info(f"[Worker] Refetch diff cho PR #{task.pr_number}: {len(code_diff)} chars")

                if not code_diff.strip():
                    if settings.MOCK_MODE:
                        code_diff = MOCK_CODE_DIFF
                    else:
                        raise RuntimeError(
                            f"Không lấy được diff/nội dung file của PR #{task.pr_number} [{task.repo_name}]. "
                            "Kiểm tra quyền 'Contents: read' của GitHub App và installation token."
                        )
                context.code_diff = code_diff

                pipeline = SequentialPipeline()
                pipeline_result = await pipeline.run(context)

                # Agent tự nuốt lỗi API và trả về issues rỗng → không được coi là "PR sạch"
                agent_errors = [
                    f"{name}: {res.get('error')}"
                    for name, res in (("reviewer", pipeline_result.get("reviewer", {})),
                                      ("security", pipeline_result.get("security", {})),
                                      ("qa", pipeline_result.get("qa", {})))
                    if isinstance(res, dict) and res.get("error")
                ]
                if agent_errors:
                    w10logger.error(f"Agent lỗi khi review PR #{task.pr_number}: {' | '.join(agent_errors)}")
                if len(agent_errors) == 3:
                    raise RuntimeError(
                        "Cả 3 Agent đều lỗi (kiểm tra GEMINI_API_KEY và GEMINI_MODEL): "
                        + " | ".join(agent_errors)
                    )

                orchestrator = DiscussionOrchestrator()
                sandbox_results = []
                sec_for_orch = {
                    "agent": "security",
                    "summary": pipeline_result["security"].get("summary", ""),
                    "issues": pipeline_result["security"].get("vulnerabilities", []),
                }
                consensus = await orchestrator.run_discussion(
                    reviewer_result=pipeline_result["reviewer"],
                    security_result=sec_for_orch,
                    qa_result=pipeline_result["qa"],
                    sandbox_results=sandbox_results,
                    pr_info={"number": task.pr_number, "title": task.pr_title},
                )
                pipeline_result["discussion"] = self._consensus_to_dict(consensus)

                report_gen = FinalReportGenerator()
                report_data = report_gen.generate(
                    pr_info={"number": task.pr_number, "title": task.pr_title},
                    reviewer_result=pipeline_result["reviewer"],
                    security_result=sec_for_orch,
                    qa_result=pipeline_result["qa"],
                    sandbox_results=sandbox_results,
                    consensus=consensus,
                )
                pipeline_result["final_report"] = report_data.get("full_report") or ""
                pipeline_result["final_report_path"] = report_data.get("file_path") or ""

            # 5. Lưu DB & Post comment qua Week 9 Integration
            #    dry_run=False khi PR thật + có token → post comment LIVE lên GitHub
            live_token = None
            is_mock_pr = task.platform == "mock" or task.repo_name == "unknown/repo" or task.pr_number == 0
            if not settings.MOCK_MODE and not is_mock_pr:
                live_token = await self._resolve_github_token(task)
            integrator = Week9PipelineIntegration(db, settings)
            post_res = await integrator.run_post_pipeline(
                session_id=db_session.id,
                pr_data={
                    "pr_number": task.pr_number,
                    "repo_name": task.repo_name,
                    "pr_title": task.pr_title,
                    "author": task.author,
                    "platform": task.platform,
                    "pr_status": "open"
                },
                pipeline_result=pipeline_result,
                github_token=live_token,
                dry_run=live_token is None,
            )

            discussion = pipeline_result.get("discussion") or {}
            final_score = discussion.get("overall_score") if isinstance(discussion, dict) else 0
            await crud.update_session_status(db, db_session.id, "completed", final_score or 0)

            task.result_summary = {
                "session_id": db_session.id,
                "issues_count": len(pipeline_result.get("reviewer", {}).get("issues", [])) +
                                len(pipeline_result.get("security", {}).get("vulnerabilities", [])),
                "tests_passed": pipeline_result.get("qa", {}).get("tests_passed", 0),
                "tests_failed": pipeline_result.get("qa", {}).get("tests_failed", 0),
                "agent_errors": [
                    f"{name}: {res.get('error')}"
                    for name, res in (("reviewer", pipeline_result.get("reviewer", {})),
                                      ("security", pipeline_result.get("security", {})),
                                      ("qa", pipeline_result.get("qa", {})))
                    if isinstance(res, dict) and res.get("error")
                ],
                "post_result": post_res.get("steps_completed", [])
            }

    async def _resolve_github_token(self, task: QueueTask) -> Optional[str]:
        """
        Ưu tiên installation token của GitHub App để comment dưới danh nghĩa bot.
        Nếu webhook/task không mang installation_id, tra DB theo repo_full_name.
        Chỉ fallback GITHUB_TOKEN khi App thực sự không khả dụng.
        """
        from config import settings
        from core import github_app_auth

        installation_id = task.installation_id
        if not installation_id:
            async with AsyncSessionLocal() as db:
                installation_id = await crud.get_installation_id_for_repo(db, task.repo_name)
        if not installation_id:
            # DB chưa đồng bộ installation → hỏi thẳng GitHub App API theo repo
            installation_id = await github_app_auth.get_repo_installation_id(task.repo_name)
        if installation_id:
            token = await github_app_auth.get_installation_token(installation_id)
            if token:
                w10logger.info(
                    f"[Queue] Dùng GitHub App installation token (installation={installation_id}) "
                    f"cho PR #{task.pr_number} [{task.repo_name}]"
                )
                return token
            w10logger.warning(
                f"[Queue] Không lấy được installation token (installation={installation_id}). "
                "Kiểm tra GITHUB_APP_ID, private key và quyền 'Issues: write' của App — "
                "tạm fallback GITHUB_TOKEN (có thể bị 403 với PAT)"
            )
        return settings.GITHUB_TOKEN or None

    async def _fetch_code_diff(self, task: QueueTask) -> str:
        """Lấy lại diff/file PR từ GitHub khi task không mang diff (worker fallback)."""
        from core.github_client import GitHubClient

        token = await self._resolve_github_token(task)
        if not token or not task.repo_name or task.repo_name in ("unknown/repo", "example/myapp"):
            return ""
        try:
            return await asyncio.to_thread(
                GitHubClient(token=token, repo=task.repo_name).build_code_diff,
                task.pr_number,
            )
        except Exception as e:
            w10logger.error(f"Không refetch được diff PR #{task.pr_number} [{task.repo_name}]: {e}")
            return ""

    @staticmethod
    def _consensus_to_dict(consensus) -> dict:
        """ConsensusResult (dataclass) → dict mà Week9PipelineIntegration đọc được."""
        data = asdict(consensus)
        data["rounds"] = data.get("discussion_rounds", [])
        return data

    def get_status(self) -> Dict[str, Any]:
        """Lấy tình trạng hiện thời của hàng đợi."""
        avg_wait = (self.total_wait_time_ms / self.total_completed) if self.total_completed > 0 else 0.0
        avg_exec = (self.total_exec_time_ms / self.total_completed) if self.total_completed > 0 else 0.0

        active_processing = sum(1 for t in self.tasks.values() if t.status == "processing")
        pending_in_queue = self.queue.qsize()

        return {
            "is_running": self.is_running,
            "num_workers": self.num_workers,
            "queue_depth": pending_in_queue,
            "active_processing": active_processing,
            "total_enqueued": self.total_enqueued,
            "total_completed": self.total_completed,
            "total_failed": self.total_failed,
            "metrics": {
                "avg_queue_wait_ms": round(avg_wait, 2),
                "avg_execution_time_ms": round(avg_exec, 2),
                "avg_total_latency_ms": round(avg_wait + avg_exec, 2),
                "throughput_per_minute": round((self.total_completed / max((time.time() - (min([t.enqueued_at for t in self.tasks.values()] or [time.time()]))) / 60, 0.01)), 2)
            }
        }

    def get_recent_tasks(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Lấy danh sách các tasks gần nhất."""
        sorted_tasks = sorted(self.tasks.values(), key=lambda t: t.enqueued_at, reverse=True)[:limit]
        return [
            {
                "task_id": t.task_id,
                "pr_number": t.pr_number,
                "repo_name": t.repo_name,
                "pr_title": t.pr_title,
                "author": t.author,
                "status": t.status,
                "worker_id": t.worker_id,
                "session_id": t.session_id,
                "queue_wait_ms": round(t.queue_wait_ms, 2),
                "execution_time_ms": round(t.execution_time_ms, 2),
                "total_latency_ms": round(t.total_latency_ms, 2),
                "enqueued_at": datetime.fromtimestamp(t.enqueued_at).strftime("%H:%M:%S"),
                "result": t.result_summary,
                "error": t.error_message
            }
            for t in sorted_tasks
        ]

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Lấy chi tiết một task theo ID."""
        t = self.tasks.get(task_id)
        if not t:
            return None
        return {
            "task_id": t.task_id,
            "pr_number": t.pr_number,
            "repo_name": t.repo_name,
            "pr_title": t.pr_title,
            "author": t.author,
            "status": t.status,
            "worker_id": t.worker_id,
            "session_id": t.session_id,
            "queue_wait_ms": round(t.queue_wait_ms, 2),
            "execution_time_ms": round(t.execution_time_ms, 2),
            "total_latency_ms": round(t.total_latency_ms, 2),
            "enqueued_at": datetime.fromtimestamp(t.enqueued_at).isoformat(),
            "started_at": datetime.fromtimestamp(t.started_at).isoformat() if t.started_at else None,
            "completed_at": datetime.fromtimestamp(t.completed_at).isoformat() if t.completed_at else None,
            "result": t.result_summary,
            "error": t.error_message
        }


# Singleton instance toàn cục
async_pr_queue = AsyncPRQueue(num_workers=3)
