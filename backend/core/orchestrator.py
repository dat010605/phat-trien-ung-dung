"""
Orchestrator - Điều phối 3 Agent chạy song song và tổng hợp kết quả
"""
import asyncio
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.reviewer_agent import ReviewerAgent
from agents.security_agent import SecurityAgent
from agents.qa_agent import QAAgent
from core.report_generator import ReportGenerator
from database import crud
from database.database import AsyncSessionLocal


class Orchestrator:
    """
    Điều phối toàn bộ quy trình DevSecOps:
    1. Nhận thông tin Pull Request
    2. Chạy 3 agent song song (asyncio.gather)
    3. Tổng hợp kết quả
    4. Sinh báo cáo
    5. Lưu vào database
    """

    def __init__(self):
        self.reviewer = ReviewerAgent()
        self.security = SecurityAgent()
        self.qa = QAAgent()
        self.report_gen = ReportGenerator()

    async def run(self, pr_info: dict, code_diff: str) -> dict:
        """
        Chạy toàn bộ pipeline DevSecOps

        Args:
            pr_info: dict chứa number, title, url, repo, author
            code_diff: Nội dung code diff từ PR

        Returns:
            dict: Kết quả tổng hợp hoàn chỉnh
        """
        pr_title = pr_info.get("title", "Unknown PR")
        pr_author = pr_info.get("author", "unknown")
        pr_number = pr_info.get("number", 0)

        print(f"\n{'='*60}")
        print(f"🚀 DEVSECOPS PIPELINE STARTED")
        print(f"   PR #{pr_number}: {pr_title}")
        print(f"   Author: {pr_author}")
        print(f"{'='*60}")

        # ===== Tạo session trong database =====
        session_id = None
        async with AsyncSessionLocal() as db:
            db_session = await crud.create_session(
                db,
                pr_number=pr_number,
                pr_title=pr_title,
                pr_url=pr_info.get("url", ""),
                repo_name=pr_info.get("repo", ""),
                author=pr_author
            )
            session_id = db_session.id
            print(f"📝 Session ID: {session_id}")

        # ===== Chạy 3 agent SONG SONG =====
        print(f"\n⚡ Chạy 3 Agent song song...")
        start_time = asyncio.get_event_loop().time()

        pr_repo = pr_info.get("repo", "")
        reviewer_result, security_result, qa_result = await asyncio.gather(
            self.reviewer.analyze(pr_title, pr_author, code_diff, repo=pr_repo),
            self.security.scan(pr_title, code_diff, author=pr_author, repo=pr_repo),
            self.qa.generate_and_run(pr_title, code_diff, repo=pr_repo),
            return_exceptions=True  # Không dừng nếu 1 agent lỗi
        )

        elapsed = asyncio.get_event_loop().time() - start_time
        print(f"\n⏱️  Hoàn thành trong {elapsed:.1f}s")

        # Xử lý nếu agent bị exception
        if isinstance(reviewer_result, Exception):
            reviewer_result = {"issues": [], "code_quality_score": 0, "summary": str(reviewer_result)}
        if isinstance(security_result, Exception):
            security_result = {"issues": [], "security_score": 0, "summary": str(security_result)}
        if isinstance(qa_result, Exception):
            qa_result = {"test_results": [], "tests_passed": 0, "tests_failed": 0}

        # ===== Lưu kết quả vào Database =====
        async with AsyncSessionLocal() as db:
            # Lưu issues từ Reviewer + Security
            all_issues = (
                reviewer_result.get("issues", []) +
                security_result.get("issues", [])
            )
            if all_issues:
                await crud.create_issues_bulk(db, session_id, all_issues)

            # Lưu test results từ QA
            test_results = qa_result.get("test_results", [])
            if test_results:
                await crud.create_test_results_bulk(db, session_id, test_results)

            # Lưu lịch sử hội thoại của từng agent
            for conv_msg in reviewer_result.get("conversation", []):
                await crud.save_conversation(
                    db, session_id, "reviewer",
                    conv_msg["role"], conv_msg["content"]
                )
            for conv_msg in security_result.get("conversation", []):
                await crud.save_conversation(
                    db, session_id, "security",
                    conv_msg["role"], conv_msg["content"]
                )

            # Lưu FAQ từ Security Agent
            for faq_entry in security_result.get("faq_entries", []):
                await crud.upsert_faq(
                    db,
                    category=faq_entry.get("category", "security"),
                    question=faq_entry.get("question", ""),
                    answer=faq_entry.get("answer", ""),
                    related_cwe=faq_entry.get("related_cwe"),
                    example_bad=faq_entry.get("example_bad"),
                    example_good=faq_entry.get("example_good"),
                )

        # ===== Tính điểm tổng hợp =====
        overall_score = self._calculate_overall_score(
            reviewer_result, security_result, qa_result
        )

        # ===== Sinh báo cáo =====
        report_data = self.report_gen.generate(
            pr_info=pr_info,
            reviewer_result=reviewer_result,
            security_result=security_result,
            qa_result=qa_result,
            overall_score=overall_score
        )

        # ===== Lưu báo cáo vào Database =====
        async with AsyncSessionLocal() as db:
            vuln_list = security_result.get("vulnerabilities", [])
            issue_list = reviewer_result.get("issues", [])

            await crud.create_report(db, session_id, {
                "summary": report_data["summary"],
                "full_report": report_data["full_report"],
                "total_issues": len(all_issues),
                "critical_count": sum(1 for i in all_issues if i.get("severity") == "critical"),
                "high_count": sum(1 for i in all_issues if i.get("severity") == "high"),
                "medium_count": sum(1 for i in all_issues if i.get("severity") == "medium"),
                "low_count": sum(1 for i in all_issues if i.get("severity") == "low"),
                "tests_passed": qa_result.get("tests_passed", 0),
                "tests_failed": qa_result.get("tests_failed", 0),
                "recommendation": report_data["recommendation"],
                "posted_to_github": False
            })

            await crud.update_session_status(db, session_id, "completed", overall_score)

        print(f"\n{'='*60}")
        print(f"✅ PIPELINE HOÀN THÀNH!")
        print(f"   📊 Overall Score: {overall_score:.1f}/100")
        print(f"   🎯 Recommendation: {report_data['recommendation']}")
        print(f"   🐛 Total Issues: {len(all_issues)}")
        print(f"   🧪 Tests: {qa_result.get('tests_passed', 0)} passed, {qa_result.get('tests_failed', 0)} failed")
        print(f"{'='*60}\n")

        return {
            "session_id": session_id,
            "overall_score": overall_score,
            "recommendation": report_data["recommendation"],
            "summary": report_data["summary"],
            "reviewer": reviewer_result,
            "security": security_result,
            "qa": qa_result,
            "full_report": report_data["full_report"]
        }

    def _calculate_overall_score(self, reviewer: dict, security: dict, qa: dict) -> float:
        """
        Tính điểm tổng hợp từ 3 agent (thang điểm 0-100)

        Trọng số:
        - Code Quality (Reviewer): 30%
        - Security (Security Agent): 50%  ← Bảo mật quan trọng nhất
        - Test Coverage (QA): 20%
        """
        code_score = reviewer.get("code_quality_score", 50) * 0.30
        security_score = security.get("security_score", 50) * 0.50

        # Tính QA score từ pass/fail ratio
        passed = qa.get("tests_passed", 0)
        failed = qa.get("tests_failed", 0)
        total_tests = passed + failed
        qa_score = (passed / total_tests * 100 if total_tests > 0 else 50) * 0.20

        return round(code_score + security_score + qa_score, 1)
