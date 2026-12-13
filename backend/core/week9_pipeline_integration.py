# -*- coding: utf-8 -*-
"""
Week 9 Pipeline Integration
════════════════════════════════════════════════════════════════════════════
Tích hợp các tính năng Tuần 9 vào luồng pipeline chính:

  1. Sau khi 3 Agent phân tích xong → tự động POST Final Report lên
     GitHub/GitLab PR comment (hoặc dry-run mode nếu không có token)
  2. Lưu toàn bộ kết quả vào database:
     - PullRequest record (upsert)
     - AgentConversation records (lịch sử hội thoại)
     - DiscussionRound records (5 vòng thảo luận)
     - DetectedIssues (chi tiết lỗi logic + lỗ hổng SQLi/XSS)
     - GitComment record (kết quả post comment)
     - SystemLog records (audit trail)
  3. Ghi log đầy đủ vào file + terminal

Log file: logs/week9_git_comment_and_db.log
"""
import os
import sys
import json
import time
from datetime import datetime
from typing import Optional, List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.week9_logger import w9logger
from core.git_comment_service import GitCommentService

# ─────────────────────────────────────────────────────────────
#  Week9PipelineIntegration
# ─────────────────────────────────────────────────────────────

class Week9PipelineIntegration:
    """
    Lớp tích hợp Tuần 9: Kết nối kết quả pipeline → DB + GitHub/GitLab.

    Usage (trong routes.py sau khi pipeline chạy xong):
        integrator = Week9PipelineIntegration(db, settings)
        await integrator.run_post_pipeline(
            session_id=session.id,
            pr_data=pr_info,
            pipeline_result=pipeline_result,
            github_token=token,   # None → dry-run
        )
    """

    def __init__(self, db_session, settings=None):
        self.db      = db_session
        self.settings = settings
        w9logger.info("Week9PipelineIntegration khởi tạo")

    async def run_post_pipeline(
        self,
        session_id:      int,
        pr_data:         dict,
        pipeline_result: dict,
        github_token:    Optional[str] = None,
        platform:        str = "github",
        dry_run:         bool = True,
    ) -> dict:
        """
        Luồng xử lý hậu pipeline Tuần 9:
        1. Upsert PullRequest record
        2. Lưu AgentConversation history
        3. Lưu DiscussionRound history
        4. Upsert DetectedIssues với agreed severity
        5. Sinh Final Report và POST lên GitHub/GitLab
        6. Lưu GitComment + update SystemLogs

        Args:
            session_id:      ID của ReviewSession hiện tại
            pr_data:         Dict thông tin PR (pr_number, repo_name, ...)
            pipeline_result: Kết quả từ SequentialPipeline.run()
            github_token:    PAT token (None = dry-run)
            platform:        "github" | "gitlab"
            dry_run:         Force dry-run (bỏ qua token)

        Returns:
            Dict tổng hợp kết quả
        """
        from database import crud

        pr_number = pr_data.get("pr_number", 0)
        repo_name = pr_data.get("repo_name", "")
        overall   = {
            "session_id":       session_id,
            "pr_number":        pr_number,
            "repo_name":        repo_name,
            "steps_completed":  [],
            "errors":           [],
        }

        w9logger.section(f"TUẦN 9 POST-PIPELINE | PR #{pr_number} [{repo_name}]")

        # ── 1. Upsert PullRequest ──────────────────────────────────────
        try:
            w9logger.info("Bước 1/5: Upsert PullRequest record")
            pr_record = await crud.upsert_pull_request(self.db, {
                **pr_data,
                "pr_status": pr_data.get("pr_status", "open"),
                "platform":  platform,
            })
            overall["pr_db_id"] = pr_record.id
            overall["steps_completed"].append("upsert_pull_request")

            await crud.write_system_log(
                self.db, level="INFO", source="week9_integration",
                event_type="db_write",
                message=f"PullRequest upserted: PR #{pr_number} [{repo_name}] → DB ID={pr_record.id}",
                session_id=session_id, pr_number=pr_number, repo_name=repo_name,
            )
        except Exception as e:
            w9logger.error(f"Bước 1 thất bại: {e}")
            overall["errors"].append(f"upsert_pull_request: {e}")

        # ── 2. Lưu conversation history ────────────────────────────────
        try:
            w9logger.info("Bước 2/5: Lưu AgentConversation history")
            convs_saved = await self._save_conversation_history(
                session_id, pipeline_result
            )
            overall["conversations_saved"] = convs_saved
            overall["steps_completed"].append("save_conversations")
        except Exception as e:
            w9logger.error(f"Bước 2 thất bại: {e}")
            overall["errors"].append(f"save_conversations: {e}")

        # ── 3. Lưu Discussion Rounds ───────────────────────────────────
        try:
            w9logger.info("Bước 3/5: Lưu DiscussionRound records")
            rounds_saved = await self._save_discussion_rounds(
                session_id, pipeline_result
            )
            overall["rounds_saved"] = rounds_saved
            overall["steps_completed"].append("save_discussion_rounds")
        except Exception as e:
            w9logger.error(f"Bước 3 thất bại: {e}")
            overall["errors"].append(f"save_discussion_rounds: {e}")

        # ── 4. Lưu Issues vào DetectedIssues ──────────────────────────
        try:
            w9logger.info("Bước 4/5: Lưu DetectedIssues (logic + security)")
            issues_saved = await self._save_detected_issues(
                session_id, pipeline_result
            )
            overall["issues_saved"] = issues_saved
            overall["steps_completed"].append("save_detected_issues")
        except Exception as e:
            w9logger.error(f"Bước 4 thất bại: {e}")
            overall["errors"].append(f"save_detected_issues: {e}")

        # ── 4b. Lưu Final Report vào bảng reports ─────────────────────
        try:
            await self._save_final_report(session_id, pr_data, pipeline_result)
            overall["steps_completed"].append("save_final_report")
        except Exception as e:
            w9logger.error(f"Lưu Final Report thất bại: {e}")
            overall["errors"].append(f"save_final_report: {e}")

        # ── 5. POST comment lên GitHub/GitLab ─────────────────────────
        try:
            w9logger.info("Bước 5/5: POST Final Report lên GitHub/GitLab PR comment")
            comment_result = await self._post_github_comment(
                session_id=session_id,
                pr_data=pr_data,
                pipeline_result=pipeline_result,
                github_token=github_token,
                platform=platform,
                dry_run=dry_run,
            )
            overall["comment_result"] = comment_result
            overall["steps_completed"].append("post_github_comment")
        except Exception as e:
            w9logger.error(f"Bước 5 thất bại: {e}")
            overall["errors"].append(f"post_github_comment: {e}")
            overall["comment_result"] = {"success": False, "error": str(e)}

        # ── Tổng kết ──────────────────────────────────────────────────
        success = len(overall["errors"]) == 0
        w9logger.section(
            f"TUẦN 9 HOÀN THÀNH | "
            f"{'✅ OK' if success else '⚠️ CÓ LỖI'} | "
            f"{len(overall['steps_completed'])}/5 bước thành công"
        )
        overall["success"] = success
        return overall

    # ─────────────────────────────────────────────────────────────────
    #  Private helpers
    # ─────────────────────────────────────────────────────────────────

    async def _save_conversation_history(
        self, session_id: int, pipeline_result: dict
    ) -> int:
        """Lưu lịch sử hội thoại 3 Agent vào bảng agent_conversations."""
        from database import crud

        saved = 0
        agents_results = {
            "reviewer":   pipeline_result.get("reviewer", {}),
            "security":   pipeline_result.get("security", {}),
            "qa":         pipeline_result.get("qa", {}),
        }

        for agent_name, result in agents_results.items():
            if not result:
                continue

            # Lưu prompt context (user message)
            prompt_summary = result.get("prompt_summary", f"Agent {agent_name} analyze PR")
            await crud.save_conversation(
                self.db,
                session_id=session_id,
                agent_name=agent_name,
                role="user",
                content=prompt_summary[:2000],
                conversation_type="ai_dialog",
            )
            saved += 1

            # Lưu response (assistant message)
            response_content = json.dumps(
                {k: v for k, v in result.items()
                 if k not in ["prompt_summary", "raw_response"]},
                ensure_ascii=False,
                indent=2
            )[:4000]
            await crud.save_conversation(
                self.db,
                session_id=session_id,
                agent_name=agent_name,
                role="assistant",
                content=response_content,
                conversation_type="ai_dialog",
            )
            saved += 1

        w9logger.db_write("agent_conversations", "BULK INSERT", None,
                          f"{saved} messages cho session {session_id}")
        return saved

    async def _save_discussion_rounds(
        self, session_id: int, pipeline_result: dict
    ) -> int:
        """Lưu 5 vòng thảo luận chéo vào bảng discussion_rounds."""
        from database import crud

        discussion_result = pipeline_result.get("discussion", {})
        rounds = discussion_result.get("rounds", [])

        if not rounds:
            w9logger.info("  Không có discussion rounds trong pipeline result")
            return 0

        await crud.save_discussion_rounds_bulk(self.db, session_id, rounds)
        w9logger.db_write("discussion_rounds", "BULK INSERT", None,
                          f"{len(rounds)} rounds cho session {session_id}")
        return len(rounds)

    async def _save_detected_issues(
        self, session_id: int, pipeline_result: dict
    ) -> int:
        """Lưu các issues (logic + security) vào bảng issues."""
        from database import crud

        all_issues = []

        # Logic issues từ Reviewer
        reviewer_issues = pipeline_result.get("reviewer", {}).get("issues", [])
        for issue in reviewer_issues:
            all_issues.append({
                "issue_type":   "logic",
                "severity":     issue.get("severity", "medium"),
                "title":        issue.get("title", "Unknown Issue"),
                "description":  issue.get("description", ""),
                "file_path":    issue.get("file_path", ""),
                "line_number":  issue.get("line_number"),
                "code_snippet": issue.get("code_snippet", ""),
                "suggestion":   issue.get("suggestion", ""),
                "source_agents": "reviewer",
                "confidence":   issue.get("confidence", 0.8),
            })

        # Security vulnerabilities từ Security Agent
        security_vulns = pipeline_result.get("security", {}).get("vulnerabilities", [])
        for vuln in security_vulns:
            all_issues.append({
                "issue_type":      "security",
                "severity":        vuln.get("severity", "high"),
                "title":           vuln.get("title", "Security Vulnerability"),
                "description":     vuln.get("description", ""),
                "file_path":       vuln.get("file_path", ""),
                "line_number":     vuln.get("line_number"),
                "code_snippet":    vuln.get("code_snippet", ""),
                "suggestion":      vuln.get("fix_recommendation", ""),
                "cwe_id":          vuln.get("cwe_id", ""),
                "owasp_category":  vuln.get("owasp_category", ""),
                "source_agents":   "security",
                "confidence":      vuln.get("confidence", 0.85),
            })

        # Discussion-confirmed issues (sau thảo luận chéo)
        discussion = pipeline_result.get("discussion", {})
        confirmed_issues = discussion.get("confirmed_issues", [])
        if confirmed_issues:
            # Cập nhật agreed_severity từ discussion
            issue_map = {i.get("title", ""): i for i in all_issues}
            for ci in confirmed_issues:
                key = ci.get("title", "")
                if key in issue_map:
                    issue_map[key]["agreed_severity"] = ci.get("agreed_severity", "")
                    issue_map[key]["is_false_positive"] = ci.get("is_false_positive", False)
                    issue_map[key]["discussion_notes"] = json.dumps(
                        ci.get("discussion_notes", []), ensure_ascii=False
                    )

        if all_issues:
            await crud.create_issues_bulk(self.db, session_id, all_issues)

        w9logger.db_write("issues", "BULK INSERT", None,
                          f"{len(all_issues)} issues ({len(reviewer_issues)} logic, "
                          f"{len(security_vulns)} security) cho session {session_id}")
        return len(all_issues)

    async def _post_github_comment(
        self,
        session_id:      int,
        pr_data:         dict,
        pipeline_result: dict,
        github_token:    Optional[str],
        platform:        str,
        dry_run:         bool,
    ) -> dict:
        """Sinh Final Report và POST lên GitHub/GitLab PR comment."""
        from database import crud

        pr_number = pr_data.get("pr_number", 0)
        repo_name = pr_data.get("repo_name", "")
        pr_title  = pr_data.get("pr_title", f"PR #{pr_number}")

        # Lấy Final Report từ pipeline result hoặc từ DB
        report_markdown = pipeline_result.get("final_report", "")

        if not report_markdown:
            # Fallback: lấy từ DB nếu đã được lưu trước
            db_report = await crud.get_session_report(self.db, session_id)
            if db_report:
                report_markdown = db_report.full_report or ""

        if not report_markdown:
            # Sinh báo cáo tối giản nếu không có
            report_markdown = self._generate_minimal_report(pr_data, pipeline_result)

        # Log request trước khi gọi API
        await crud.write_system_log(
            self.db, level="INFO", source="week9_integration",
            event_type="git_api_request",
            message=f"Chuẩn bị POST comment lên PR #{pr_number} [{repo_name}]",
            details={
                "platform":      platform,
                "dry_run":       dry_run or not github_token,
                "report_length": len(report_markdown),
                "token_set":     bool(github_token),
            },
            session_id=session_id, pr_number=pr_number, repo_name=repo_name,
            http_method="POST",
            http_url=f"https://api.github.com/repos/{repo_name}/issues/{pr_number}/comments",
        )

        # Khởi tạo service
        service = GitCommentService(
            platform=platform,
            token=github_token,
            repo=repo_name,
            dry_run=dry_run or not github_token,
        )

        # POST comment
        comment_result = await service.post_report(
            pr_number=pr_number,
            report_markdown=report_markdown,
            pr_title=pr_title,
        )

        # Lưu kết quả vào database
        await crud.save_git_comment(
            self.db, session_id, comment_result, pr_number, repo_name
        )

        # Cập nhật report nếu thành công
        if comment_result.success:
            await crud.update_report_github_posted(
                self.db, session_id, comment_result.comment_url
            )

        # Log response
        await crud.write_system_log(
            self.db, level="INFO" if comment_result.success else "ERROR",
            source="week9_integration",
            event_type="git_api_response",
            message=(
                f"POST comment {'OK' if comment_result.success else 'FAILED'} | "
                f"HTTP {comment_result.http_status} | "
                f"{'[DRY-RUN]' if comment_result.is_dry_run else '[LIVE]'}"
            ),
            details={
                "success":     comment_result.success,
                "comment_id":  str(comment_result.comment_id),
                "comment_url": comment_result.comment_url,
                "elapsed_ms":  comment_result.elapsed_ms,
                "truncated":   comment_result.truncated,
                "dry_run":     comment_result.is_dry_run,
            },
            session_id=session_id, pr_number=pr_number, repo_name=repo_name,
            http_method="POST",
            http_status=comment_result.http_status,
            elapsed_ms=comment_result.elapsed_ms,
        )

        return {
            "success":          comment_result.success,
            "platform":         comment_result.platform,
            "comment_id":       comment_result.comment_id,
            "comment_url":      comment_result.comment_url,
            "http_status":      comment_result.http_status,
            "is_dry_run":       comment_result.is_dry_run,
            "truncated":        comment_result.truncated,
            "original_length":  comment_result.original_length,
            "posted_length":    comment_result.posted_length,
            "elapsed_ms":       comment_result.elapsed_ms,
        }

    async def _save_final_report(self, session_id: int, pr_data: dict,
                                 pipeline_result: dict) -> int:
        """
        Lưu Final Report vào bảng reports để web đọc được qua
        GET /api/history/pr/{session_id}/report.
        """
        from database import crud

        report_markdown = pipeline_result.get("final_report", "")
        if not report_markdown:
            report_markdown = self._generate_minimal_report(pr_data, pipeline_result)

        existing = await crud.get_session_report(self.db, session_id)
        if existing:
            existing.full_report = report_markdown
            if not existing.summary:
                existing.summary = f"Báo cáo review PR #{pr_data.get('pr_number', 0)}"
            await self.db.commit()
            w9logger.db_write("reports", "UPDATE", existing.id, f"session {session_id}")
            return existing.id

        reviewer   = pipeline_result.get("reviewer", {}) or {}
        security   = pipeline_result.get("security", {}) or {}
        qa         = pipeline_result.get("qa", {}) or {}
        discussion = pipeline_result.get("discussion", {}) or {}

        issues = list(reviewer.get("issues", [])) + list(security.get("vulnerabilities", []))
        counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
        for issue in issues:
            sev = (issue.get("agreed_severity") or issue.get("severity") or "medium").lower()
            if sev in counts:
                counts[sev] += 1

        report = await crud.create_report(self.db, session_id, {
            "summary": discussion.get("consensus_summary")
                       or f"Review PR #{pr_data.get('pr_number', 0)} hoàn tất.",
            "full_report": report_markdown,
            "total_issues": len(issues),
            "critical_count": counts["critical"],
            "high_count": counts["high"],
            "medium_count": counts["medium"],
            "low_count": counts["low"],
            "tests_passed": qa.get("tests_passed", 0),
            "tests_failed": qa.get("tests_failed", 0),
            "recommendation": discussion.get("recommendation") or "NEEDS_WORK",
            "overall_score_after_discussion": discussion.get("overall_score"),
            "false_positive_count": len(discussion.get("false_positives", []) or []),
            "sandbox_pass_count": 0,
            "sandbox_fail_count": 0,
            "report_file_path": pipeline_result.get("final_report_path") or None,
        })
        return report.id

    def _generate_minimal_report(self, pr_data: dict, pipeline_result: dict) -> str:
        """Sinh báo cáo tối giản khi không có Final Report đầy đủ."""
        reviewer  = pipeline_result.get("reviewer", {})
        security  = pipeline_result.get("security", {})
        qa        = pipeline_result.get("qa", {})
        pr_number = pr_data.get("pr_number", 0)
        repo_name = pr_data.get("repo_name", "")
        pr_title  = pr_data.get("pr_title", f"PR #{pr_number}")

        issues_count = len(reviewer.get("issues", []))
        vulns_count  = len(security.get("vulnerabilities", []))
        rev_score    = reviewer.get("code_quality_score", 0)
        sec_score    = security.get("security_score", 0)
        qa_passed    = qa.get("tests_passed", 0)
        qa_failed    = qa.get("tests_failed", 0)

        ts = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        return f"""# 🤖 DevSecOps Multi-Agent Report

> **Pull Request #{pr_number}**: {pr_title}
> **Repository**: `{repo_name}` | **Analyzed at**: {ts}

---

## 📊 Kết quả tổng hợp

| Chỉ số | Giá trị |
|--------|---------|
| Logic Issues | **{issues_count}** |
| Security Vulnerabilities | **{vulns_count}** |
| Code Quality Score | **{rev_score}/100** |
| Security Score | **{sec_score}/100** |
| Tests Passed | **{qa_passed}** |
| Tests Failed | **{qa_failed}** |

## 🔴 Lỗi Logic (Agent 1 - Reviewer)
{"".join(f"- [{i.get('severity','?').upper()}] {i.get('title','')}: {i.get('description','')[:100]}\n" for i in reviewer.get("issues", [])[:5]) or "_Không phát hiện lỗi logic._"}

## 🔒 Lỗ hổng Bảo mật (Agent 2 - Security)
{"".join(f"- [{v.get('severity','?').upper()}] {v.get('title','')}: {v.get('description','')[:100]}\n" for v in security.get("vulnerabilities", [])[:5]) or "_Không phát hiện lỗ hổng bảo mật._"}

---
*Báo cáo tự động bởi DevSecOps Multi-Agent System — Tuần 9*
"""
