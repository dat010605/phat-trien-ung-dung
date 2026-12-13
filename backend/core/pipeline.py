"""
Agent Context & Sequential Pipeline - Tuần 5
==============================================
Module định nghĩa:
  1. AgentContext  - Dataclass truyền dữ liệu giữa các Agent
  2. PipelineStep - Kết quả của từng bước pipeline
  3. SequentialPipeline - Chạy Agent 1 → Agent 2 nối tiếp,
     Agent 2 nhận được kết quả của Agent 1 trước khi phân tích

Thiết kế:
  - Agent 1 (Reviewer) chạy trước, tìm lỗi logic
  - Kết quả Agent 1 được đóng gói vào AgentContext
  - Agent 2 (Security) nhận AgentContext, biết trước những lỗi
    logic nào đã được phát hiện để tránh báo cáo trùng lặp
    và có thể tập trung vào lỗi bảo mật thực sự
"""
import asyncio
import time
from dataclasses import dataclass, field
from typing import Any
from datetime import datetime

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.reviewer_agent import ReviewerAgent
from agents.security_agent import SecurityAgent
from agents.qa_agent import QAAgent


# =============================================================================
# DATA STRUCTURES - Cấu trúc dữ liệu truyền giữa các Agent
# =============================================================================

@dataclass
class AgentContext:
    """
    Ngữ cảnh được truyền giữa các Agent trong pipeline.

    Đây là "kênh giao tiếp" giữa Agent 1 và Agent 2:
    - Agent 1 ghi kết quả vào đây sau khi hoàn thành
    - Agent 2 đọc kết quả của Agent 1 từ đây trước khi phân tích
    """
    # Thông tin Pull Request
    pr_number: int = 0
    pr_title: str = ""
    pr_author: str = ""
    pr_url: str = ""
    pr_repo: str = ""
    code_diff: str = ""

    # Kết quả Agent 1 (Reviewer) - được điền sau khi Agent 1 chạy xong
    reviewer_summary: str = ""
    reviewer_score: int = 0
    reviewer_issues: list = field(default_factory=list)   # List các lỗi logic
    reviewer_positive: list = field(default_factory=list)
    reviewer_done: bool = False
    reviewer_elapsed: float = 0.0

    # Metadata pipeline
    pipeline_started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    session_id: int = 0

    # Kết quả QA (Tuần 5)
    qa_done: bool = False
    qa_elapsed: float = 0.0
    qa_passed: int = 0
    qa_failed: int = 0

    def get_reviewer_summary_for_security(self) -> str:
        """
        Tóm tắt kết quả Reviewer để truyền cho Security Agent.
        Security Agent dùng thông tin này để:
          - Không báo cáo lại lỗi logic mà Reviewer đã tìm thấy
          - Tập trung vào khía cạnh bảo mật riêng biệt
        """
        if not self.reviewer_done or not self.reviewer_issues:
            return "(Agent 1 chưa tìm thấy lỗi logic nào)"

        lines = [
            f"=== KẾT QUẢ TỪ AGENT 1 (Code Reviewer) ===",
            f"Score: {self.reviewer_score}/100",
            f"Tổng số lỗi logic: {len(self.reviewer_issues)}",
            "",
            "Các lỗi logic đã được Agent 1 phát hiện:"
        ]
        for i, issue in enumerate(self.reviewer_issues, 1):
            sev = issue.get("severity", "?").upper()
            title = issue.get("title", "Unknown")
            file_p = issue.get("file_path", "")
            line = issue.get("line_number", "?")
            lines.append(f"  {i}. [{sev}] {title} ({file_p}:{line})")

        lines.append("\nLưu ý: Hãy tập trung vào LỖ HỔNG BẢO MẬT, không lặp lại các lỗi logic trên.")
        return "\n".join(lines)


@dataclass
class PipelineStep:
    """Kết quả của một bước trong pipeline"""
    agent_name: str
    status: str           # "success" | "failed" | "skipped"
    result: dict = field(default_factory=dict)
    elapsed_seconds: float = 0.0
    error: str = ""
    started_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())


# =============================================================================
# SEQUENTIAL PIPELINE - Agent 1 → Agent 2 nối tiếp
# =============================================================================

class SequentialPipeline:
    """
    Pipeline chạy Agent 1 → Agent 2 tuần tự (nối tiếp).

    Luồng xử lý Tuần 5:
    ┌──────────────────────────────────────────────────────┐
    │  PR Info + Code Diff                                 │
    │          │                                           │
    │          ▼                                           │
    │  ┌───────────────┐                                   │
    │  │  Agent 1      │  Reviewer: Tìm lỗi logic         │
    │  │  Reviewer     │                                   │
    │  └───────┬───────┘                                   │
    │          │ reviewer_issues (lỗi đã tìm)             │
    │          ▼                                           │
    │  AgentContext  ←── Đóng gói kết quả A1              │
    │          │                                           │
    │          ▼                                           │
    │  ┌───────────────┐                                   │
    │  │  Agent 2      │  Security: Tìm lỗ hổng bảo mật  │
    │  │  Security     │  (có context từ Agent 1)         │
    │  └───────┬───────┘                                   │
    │          │                                           │
    │          ▼                                           │
    │  PipelineResult (tổng hợp)                          │
    └──────────────────────────────────────────────────────┘
    """

    def __init__(self):
        self.reviewer = ReviewerAgent()
        self.security = SecurityAgent()
        self.qa = QAAgent()

    async def run(self, context: AgentContext) -> dict:
        """
        Chạy pipeline nối tiếp: Agent 1 → Agent 2.

        Args:
            context: AgentContext chứa thông tin PR và code diff

        Returns:
            dict: Kết quả tổng hợp gồm steps, reviewer, security, context
        """
        steps: list[PipelineStep] = []

        _banner("SEQUENTIAL PIPELINE STARTED", f"PR #{context.pr_number}: {context.pr_title}")

        # ==================================================================
        # BƯỚC 1: Agent 1 - Code Reviewer
        # ==================================================================
        _log("STEP 1/2", "Agent 1 (Reviewer) bắt đầu phân tích lỗi logic...")
        step1 = await self._run_reviewer(context)
        steps.append(step1)

        if step1.status == "success":
            # Đóng gói kết quả vào context để Agent 2 sử dụng
            context.reviewer_summary = step1.result.get("summary", "")
            context.reviewer_score = step1.result.get("code_quality_score", 0)
            context.reviewer_issues = step1.result.get("issues", [])
            context.reviewer_positive = step1.result.get("positive_notes", [])
            context.reviewer_done = True
            context.reviewer_elapsed = step1.elapsed_seconds

            _log("STEP 1/2 ✅", f"Reviewer hoàn thành: {len(context.reviewer_issues)} lỗi logic, "
                                f"score={context.reviewer_score}/100, time={step1.elapsed_seconds:.1f}s")
            # In ra các issues chính để log rõ ràng
            for i, issue in enumerate(context.reviewer_issues[:3], 1):
                sev = issue.get("severity", "?").upper()
                _log(f"  Issue #{i}", f"[{sev}] {issue.get('title', '')}")
            if len(context.reviewer_issues) > 3:
                _log("  ...", f"và {len(context.reviewer_issues) - 3} issues khác")
        else:
            _log("STEP 1/2 ❌", f"Reviewer thất bại: {step1.error}")

        # ==================================================================
        # BƯỚC 2: Agent 2 - Security Specialist
        #         Nhận context đầy đủ từ Agent 1
        # ==================================================================
        _log("STEP 2/2", "Agent 2 (Security) bắt đầu quét bảo mật...")
        _log("  →", "Nhận context từ Agent 1: " + context.get_reviewer_summary_for_security()[:200] + "...")
        step2 = await self._run_security(context)
        steps.append(step2)

        if step2.status == "success":
            vuln_count = len(step2.result.get("vulnerabilities", []))
            sec_score = step2.result.get("security_score", 0)
            risk = step2.result.get("risk_level", "unknown").upper()
            _log("STEP 2/3 ✅", f"Security hoàn thành: {vuln_count} lỗ hổng, "
                                f"score={sec_score}/100, risk={risk}, time={step2.elapsed_seconds:.1f}s")
        else:
            _log("STEP 2/3 ❌", f"Security thất bại: {step2.error}")

        # ==================================================================
        # BƯỚC 3: Agent 3 - QA Agent
        #         Sinh Unit test
        # ==================================================================
        _log("STEP 3/3", "Agent 3 (QA) bắt đầu sinh unit test...")
        step3 = await self._run_qa(context)
        steps.append(step3)

        if step3.status == "success":
            context.qa_done = True
            context.qa_elapsed = step3.elapsed_seconds
            context.qa_passed = step3.result.get("tests_passed", 0)
            context.qa_failed = step3.result.get("tests_failed", 0)
            _log("STEP 3/3 ✅", f"QA hoàn thành: passed={context.qa_passed}, failed={context.qa_failed}, "
                                f"time={step3.elapsed_seconds:.1f}s")
        else:
            _log("STEP 3/3 ❌", f"QA thất bại: {step3.error}")

        _banner("PIPELINE COMPLETE",
                f"Total: {sum(s.elapsed_seconds for s in steps):.1f}s | "
                f"Issues: {len(context.reviewer_issues)} logic + "
                f"{len(step2.result.get('vulnerabilities', []))} security | "
                f"QA: {context.qa_passed} pass, {context.qa_failed} fail")

        return {
            "context": context,
            "steps": steps,
            "reviewer": step1.result,
            "security": step2.result,
            "qa": step3.result,
            "pipeline_success": all(s.status == "success" for s in steps),
        }

    # --------------------------------------------------------------------------
    # Private helpers
    # --------------------------------------------------------------------------

    async def _run_reviewer(self, context: AgentContext) -> PipelineStep:
        """Chạy Agent 1 và bắt exception nếu có"""
        t0 = time.monotonic()
        try:
            result = await self.reviewer.analyze(
                pr_title=context.pr_title,
                author=context.pr_author,
                code_diff=context.code_diff,
                repo=context.pr_repo,
            )
            elapsed = time.monotonic() - t0
            return PipelineStep(
                agent_name="reviewer",
                status="failed" if result.get("error") else "success",
                result=result,
                elapsed_seconds=round(elapsed, 2),
                error=result.get("error"),
            )
        except Exception as e:
            elapsed = time.monotonic() - t0
            return PipelineStep(
                agent_name="reviewer",
                status="failed",
                result={"issues": [], "code_quality_score": 0},
                elapsed_seconds=round(elapsed, 2),
                error=str(e),
            )

    async def _run_security(self, context: AgentContext) -> PipelineStep:
        """
        Chạy Agent 2 với enriched context từ Agent 1.
        Security Agent nhận thêm reviewer_context trong prompt.
        """
        t0 = time.monotonic()
        try:
            result = await self.security.scan(
                pr_title=context.pr_title,
                code_diff=context.code_diff,
                author=context.pr_author,
                repo=context.pr_repo,
                reviewer_context=context.get_reviewer_summary_for_security(),  # ← MỚI
            )
            elapsed = time.monotonic() - t0
            return PipelineStep(
                agent_name="security",
                status="failed" if result.get("error") else "success",
                result=result,
                elapsed_seconds=round(elapsed, 2),
                error=result.get("error"),
            )
        except Exception as e:
            elapsed = time.monotonic() - t0
            return PipelineStep(
                agent_name="security",
                status="failed",
                result={"vulnerabilities": [], "security_score": 0},
                elapsed_seconds=round(elapsed, 2),
                error=str(e),
            )

    async def _run_qa(self, context: AgentContext) -> PipelineStep:
        """Chạy QA Agent"""
        t0 = time.monotonic()
        try:
            result = await self.qa.generate_and_run(
                pr_title=context.pr_title,
                code_diff=context.code_diff,
                repo=context.pr_repo,
            )
            elapsed = time.monotonic() - t0
            return PipelineStep(
                agent_name="qa",
                status="failed" if result.get("error") else "success",
                result=result,
                elapsed_seconds=round(elapsed, 2),
                error=result.get("error"),
            )
        except Exception as e:
            elapsed = time.monotonic() - t0
            return PipelineStep(
                agent_name="qa",
                status="failed",
                result={"test_results": [], "tests_passed": 0, "tests_failed": 0},
                elapsed_seconds=round(elapsed, 2),
                error=str(e),
            )


# =============================================================================
# Utility: Logging helpers
# =============================================================================

def _banner(title: str, subtitle: str = ""):
    sep = "=" * 60
    print(f"\n{sep}")
    print(f"  {title}")
    if subtitle:
        print(f"  {subtitle}")
    print(f"{sep}")


def _log(label: str, message: str):
    ts = datetime.utcnow().strftime("%H:%M:%S")
    print(f"[{ts}] {label}: {message}")
