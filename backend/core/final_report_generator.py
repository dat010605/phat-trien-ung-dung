"""
Final Report Generator - Tuần 8
─────────────────────────────────
Tổng hợp toàn bộ kết quả sau thảo luận thành báo cáo Markdown chi tiết.
Bao gồm:
  - Executive Summary
  - Kết quả Sandbox Execution
  - Chi tiết 5 vòng thảo luận
  - Danh sách issues đã được consensus
  - False Positives bị loại bỏ
  - Khuyến nghị hành động
  - Metrics & Statistics
"""
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.logger import logger
from core.sandbox_runner import SandboxResult
from core.discussion_orchestrator import ConsensusResult, NormalizedIssue


# ─────────────────────────────────────────────────────────────
#  Severity Icons & Colors (Markdown-compatible)
# ─────────────────────────────────────────────────────────────
SEV_EMOJI = {
    "critical": "🔴",
    "high":     "🟠",
    "medium":   "🟡",
    "low":      "🔵",
    "info":     "⚪",
}

SEV_BADGE = {
    "critical": "**`CRITICAL`**",
    "high":     "**`HIGH`**",
    "medium":   "`MEDIUM`",
    "low":      "`LOW`",
    "info":     "`INFO`",
}

STATUS_EMOJI = {
    "passed":  "✅",
    "failed":  "❌",
    "error":   "💥",
    "timeout": "⏰",
    "skipped": "⏭️",
}

RECOMMENDATION_DISPLAY = {
    "APPROVE":          "✅ **APPROVE** — Code sẵn sàng merge",
    "NEEDS_WORK":       "🟡 **NEEDS WORK** — Cần cải thiện trước khi merge",
    "REQUEST_CHANGES":  "❌ **REQUEST CHANGES** — Phải sửa lỗi nghiêm trọng trước",
}


# ─────────────────────────────────────────────────────────────
#  FinalReportGenerator
# ─────────────────────────────────────────────────────────────
class FinalReportGenerator:
    """
    Sinh báo cáo Markdown chuẩn sau quá trình thảo luận chéo.

    Cấu trúc báo cáo:
    1. Header & Metadata
    2. Executive Summary
    3. Score Dashboard
    4. Sandbox Execution Results
    5. Multi-Agent Discussion Log
    6. Confirmed Issues (Critical → Low)
    7. False Positives Removed
    8. Action Plan
    9. Raw Statistics
    10. Footer
    """

    def __init__(self, output_dir: Optional[str] = None):
        if output_dir:
            self.output_dir = Path(output_dir)
        else:
            self.output_dir = Path(__file__).parent.parent.parent / "reports"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        logger.report(f"FinalReportGenerator khởi tạo | output: {self.output_dir}")

    # ── Public API ──────────────────────────────────────────────

    def generate(
        self,
        pr_info: dict,
        reviewer_result: dict,
        security_result: dict,
        qa_result: dict,
        sandbox_results: list[SandboxResult],
        consensus: ConsensusResult,
    ) -> dict:
        """
        Sinh báo cáo Markdown đầy đủ.

        Returns:
            dict với keys: full_report (str), file_path (str), summary (str), recommendation (str)
        """
        logger.section("XUẤT FINAL REPORT MARKDOWN")

        pr_number = pr_info.get("number", "?")
        pr_title  = pr_info.get("title", "Unknown PR")

        logger.report(f"Bắt đầu sinh báo cáo cho PR #{pr_number}: {pr_title}")

        sections = [
            self._section_header(pr_info, consensus),
            self._section_executive_summary(pr_info, consensus, sandbox_results),
            self._section_score_dashboard(reviewer_result, security_result,
                                          qa_result, sandbox_results, consensus),
            self._section_sandbox_results(sandbox_results),
            self._section_discussion_log(consensus),
            self._section_confirmed_issues(consensus.confirmed_issues),
            self._section_false_positives(consensus.false_positives),
            self._section_action_plan(consensus.confirmed_issues),
            self._section_statistics(pr_info, consensus, sandbox_results,
                                     reviewer_result, security_result, qa_result),
            self._section_footer(pr_info),
        ]

        full_report = "\n\n".join(s for s in sections if s)
        logger.report(f"Báo cáo sinh xong: {len(full_report)} ký tự")

        # Lưu file
        file_path = self._save_report(pr_number, full_report)

        # Tóm tắt ngắn
        summary = self._build_summary(pr_info, consensus, sandbox_results)

        return {
            "full_report": full_report,
            "file_path": str(file_path),
            "summary": summary,
            "recommendation": consensus.recommendation,
        }

    # ── Section Builders ────────────────────────────────────────

    def _section_header(self, pr_info: dict, consensus: ConsensusResult) -> str:
        now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        risk_emoji = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}.get(
            consensus.overall_risk, "⚪"
        )
        rec_display = RECOMMENDATION_DISPLAY.get(
            consensus.recommendation, consensus.recommendation
        )

        logger.report("  [1/10] Sinh phần Header...")

        return f"""# 🤖 DevSecOps Multi-Agent Report — Tuần 8

> **Pull Request #{pr_info.get('number', '?')}**: {pr_info.get('title', 'N/A')}
> **Author**: `{pr_info.get('author', 'N/A')}` | **Repository**: `{pr_info.get('repo', 'N/A')}`
> **Branch**: `{pr_info.get('head_branch', 'feature')}` → `{pr_info.get('base_branch', 'main')}`
> **Thời gian phân tích**: {now}
> **Overall Risk**: {risk_emoji} `{consensus.overall_risk.upper()}`

---

## 🎯 Kết luận

{rec_display}

> **Overall Score**: **{consensus.overall_score}/100**"""

    def _section_executive_summary(
        self,
        pr_info: dict,
        consensus: ConsensusResult,
        sandbox_results: list[SandboxResult],
    ) -> str:
        logger.report("  [2/10] Sinh Executive Summary...")

        crit = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "critical")
        high = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "high")
        med  = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "medium")
        low  = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "low")

        sb_pass = sum(r.passed for r in sandbox_results)
        sb_fail = sum(r.failed + r.errors for r in sandbox_results)

        return f"""---

## 📋 Executive Summary

Hệ thống Multi-Agent DevSecOps đã phân tích Pull Request #{pr_info.get('number', '?')} thông qua **5 vòng thảo luận chéo** giữa 3 Agent chuyên biệt và **môi trường sandbox thực thi**.

### Quy trình phân tích (Tuần 8)
```
Agent 1 (Reviewer)  ─┐
Agent 2 (Security)  ─┼→ [Thảo luận chéo 5 vòng] → Consensus → Final Report
Agent 3 (QA)        ─┘         ↕
                         [Sandbox Runner]
                         pytest / jest thực thi
```

### Kết quả tổng hợp

| Chỉ số | Giá trị |
|--------|---------|
| 🐛 Issues xác nhận | **{len(consensus.confirmed_issues)}** ({crit}🔴 {high}🟠 {med}🟡 {low}🔵) |
| 🚫 False Positives loại bỏ | **{len(consensus.false_positives)}** ({consensus.false_positive_rate}%) |
| 🧪 Sandbox Tests | {sb_pass} ✅ passed / {sb_fail} ❌ failed |
| 📊 Overall Score | **{consensus.overall_score}/100** |
| ⚠️ Risk Level | **{consensus.overall_risk.upper()}** |

{consensus.consensus_summary}"""

    def _section_score_dashboard(
        self,
        reviewer_result: dict,
        security_result: dict,
        qa_result: dict,
        sandbox_results: list[SandboxResult],
        consensus: ConsensusResult,
    ) -> str:
        logger.report("  [3/10] Sinh Score Dashboard...")

        def score_bar(score: float, width: int = 20) -> str:
            filled = int(score / 100 * width)
            bar = "█" * filled + "░" * (width - filled)
            return f"`{bar}` {score:.0f}%"

        def score_emoji(s: float) -> str:
            if s >= 80: return "🟢"
            elif s >= 60: return "🟡"
            elif s >= 40: return "🟠"
            return "🔴"

        code_score = reviewer_result.get("code_quality_score", 0)
        sec_score  = security_result.get("security_score", 0)

        sb_pass  = sum(r.passed for r in sandbox_results)
        sb_total = sum(r.total_tests for r in sandbox_results)
        qa_score = (sb_pass / max(sb_total, 1) * 100) if sb_total else 0

        return f"""---

## 📊 Score Dashboard

| Agent | Điểm | Progress | Trọng số |
|-------|------|----------|----------|
| 🔍 Code Quality (Agent 1) | {code_score}/100 | {score_bar(code_score)} | 30% |
| 🛡️ Security Score (Agent 2) | {sec_score}/100 | {score_bar(sec_score)} | 50% |
| 🧪 QA / Sandbox (Agent 3) | {qa_score:.0f}/100 | {score_bar(qa_score)} | 20% |
| **🏆 Overall (sau thảo luận)** | **{consensus.overall_score}/100** | {score_bar(consensus.overall_score)} | — |

> **Ghi chú**: Overall Score đã được điều chỉnh sau 5 vòng thảo luận chéo và penalty từ confirmed issues.
>
> Penalty: Critical issues (-10 điểm/issue), High (-5), Medium (-2). Tổng penalty tối đa: -40 điểm."""

    def _section_sandbox_results(self, sandbox_results: list[SandboxResult]) -> str:
        logger.report("  [4/10] Sinh Sandbox Execution Results...")

        if not sandbox_results:
            return """---

## 🧪 Sandbox Execution Results

> ℹ️ Không có sandbox results. Agent 3 không sinh ra test suite có thể chạy."""

        lines = [
            "---\n",
            "## 🧪 Sandbox Execution Results\n",
            f"> Chạy trong môi trường subprocess cô lập | Timeout: 60s/suite\n",
            "",
            "| Suite | Framework | Status | Passed | Failed | Errors | Thời gian |",
            "|-------|-----------|--------|--------|--------|--------|-----------|",
        ]

        for r in sandbox_results:
            status_icon = STATUS_EMOJI.get(r.overall_status, "❓")
            lines.append(
                f"| `{r.suite_name}` | {r.framework} | {status_icon} {r.overall_status} "
                f"| {r.passed} | {r.failed} | {r.errors} | {r.execution_time}s |"
            )

        # Chi tiết test cases cho failed suites
        failed_suites = [r for r in sandbox_results if r.overall_status in ("failed", "error")]
        if failed_suites:
            lines.append("\n### ❌ Failed Test Details\n")
            for suite in failed_suites[:3]:  # Tối đa 3 suite
                lines.append(f"#### Suite: `{suite.suite_name}`\n")
                if suite.raw_output:
                    lines.append("```")
                    lines.append(suite.raw_output[:800])
                    lines.append("```\n")

        # Sandbox summary
        total_pass = sum(r.passed for r in sandbox_results)
        total_fail = sum(r.failed + r.errors for r in sandbox_results)
        pass_rate  = total_pass / max(total_pass + total_fail, 1) * 100

        lines.extend([
            "",
            f"**Tổng kết Sandbox**: {total_pass} ✅ passed | {total_fail} ❌ failed | "
            f"Pass rate: **{pass_rate:.0f}%**",
        ])

        return "\n".join(lines)

    def _section_discussion_log(self, consensus: ConsensusResult) -> str:
        logger.report("  [5/10] Sinh Discussion Log...")

        lines = [
            "---\n",
            "## 💬 Multi-Agent Discussion Log\n",
            f"> **{len(consensus.discussion_rounds)} vòng thảo luận** | "
            f"{consensus.total_issues_before} → {consensus.total_issues_after} issues\n",
        ]

        round_icons = {1: "🎙️", 2: "🔄", 3: "🧪", 4: "🔬", 5: "⚖️"}

        for rnd in consensus.discussion_rounds:
            icon = round_icons.get(rnd.round_number, "💬")
            lines.extend([
                f"\n### {icon} Round {rnd.round_number}: {rnd.topic}\n",
                f"**Thời gian**: {rnd.timestamp[:19].replace('T', ' ')}\n",
                "**Lập luận của từng Agent:**\n",
            ])

            agent_emojis = {"reviewer": "🔍", "security": "🛡️", "qa": "🧪"}
            for agent, arg in rnd.arguments.items():
                emoji = agent_emojis.get(agent, "🤖")
                lines.extend([
                    f"<details>",
                    f"<summary>{emoji} <strong>Agent {agent.title()}</strong></summary>\n",
                    f"{arg}\n",
                    f"</details>\n",
                ])

            lines.extend([
                f"\n**📋 Verdict**: {rnd.verdict}\n",
                f"> *{rnd.reasoning}*",
            ])

        return "\n".join(lines)

    def _section_confirmed_issues(self, confirmed: list[NormalizedIssue]) -> str:
        logger.report(f"  [6/10] Sinh Confirmed Issues ({len(confirmed)} issues)...")

        if not confirmed:
            return """---

## ✅ Confirmed Issues

> 🎉 Không có issues nào được xác nhận sau quá trình thảo luận chéo!"""

        lines = [
            "---\n",
            f"## 🐛 Confirmed Issues ({len(confirmed)} vấn đề)\n",
            f"> Sau 5 vòng thảo luận, các issues sau được xác nhận là thực sự tồn tại.\n",
        ]

        # Nhóm theo severity
        for sev in ("critical", "high", "medium", "low", "info"):
            sev_issues = [i for i in confirmed if i.agreed_severity == sev]
            if not sev_issues:
                continue

            emoji = SEV_EMOJI.get(sev, "⚪")
            badge = SEV_BADGE.get(sev, sev.upper())
            lines.append(f"\n### {emoji} {badge} Issues ({len(sev_issues)})\n")

            for i, issue in enumerate(sev_issues, 1):
                source_str = " + ".join(issue.source_agents)
                changed = (issue.original_severity != issue.agreed_severity)
                sev_note = (
                    f" *(điều chỉnh từ `{issue.original_severity.upper()}`)*"
                    if changed else ""
                )
                confidence_bar = "█" * int(issue.confidence * 5) + "░" * (5 - int(issue.confidence * 5))

                lines.extend([
                    f"#### {emoji} Issue #{i}: {issue.title}",
                    f"",
                    f"| Thuộc tính | Giá trị |",
                    f"|-----------|---------|",
                    f"| **ID** | `{issue.issue_id}` |",
                    f"| **Severity** | {SEV_BADGE.get(issue.agreed_severity, issue.agreed_severity)}{sev_note} |",
                    f"| **Type** | `{issue.issue_type}` |",
                    f"| **Source** | {source_str} |",
                    f"| **Confidence** | `{confidence_bar}` {issue.confidence:.0%} |",
                ])

                if issue.file_path:
                    lines.append(f"| **File** | `{issue.file_path}` |")
                if issue.line_number:
                    lines.append(f"| **Line** | {issue.line_number} |")
                if issue.cwe_id:
                    lines.append(f"| **CWE** | `{issue.cwe_id}` |")
                if issue.owasp_category:
                    lines.append(f"| **OWASP** | {issue.owasp_category} |")

                lines.append("")

                if issue.description:
                    lines.extend([
                        f"**📝 Mô tả**:",
                        f"{issue.description}\n",
                    ])

                if issue.suggestion:
                    lines.extend([
                        f"**💡 Khắc phục đề xuất**:",
                        f"{issue.suggestion}\n",
                    ])

                if issue.discussion_notes:
                    lines.append("**🗒️ Discussion Notes**:")
                    for note in issue.discussion_notes[-3:]:  # Tối đa 3 notes
                        lines.append(f"- {note}")
                    lines.append("")

                lines.append("---")

        return "\n".join(lines)

    def _section_false_positives(self, false_pos: list[NormalizedIssue]) -> str:
        logger.report(f"  [7/10] Sinh False Positives ({len(false_pos)} items)...")

        if not false_pos:
            return """---

## 🚫 False Positives Eliminated

> Không có false positives nào được loại bỏ trong lần phân tích này."""

        lines = [
            "---\n",
            f"## 🚫 False Positives Eliminated ({len(false_pos)} mục)\n",
            "> Các cảnh báo sau đã được 3 agent đồng thuận loại bỏ do thiếu bằng chứng đủ mạnh.\n",
            "",
            "| # | Issue | Severity gốc | Lý do loại bỏ |",
            "|---|-------|-------------|---------------|",
        ]

        for i, fp in enumerate(false_pos, 1):
            reason_short = fp.false_positive_reason[:80] + ("..." if len(fp.false_positive_reason) > 80 else "")
            lines.append(
                f"| {i} | {fp.title[:50]} | `{fp.original_severity.upper()}` | {reason_short} |"
            )

        return "\n".join(lines)

    def _section_action_plan(self, confirmed: list[NormalizedIssue]) -> str:
        logger.report("  [8/10] Sinh Action Plan...")

        if not confirmed:
            return """---

## 📋 Action Plan

> Không có hành động bắt buộc nào. Code đạt chất lượng tốt!"""

        lines = [
            "---\n",
            "## 📋 Action Plan\n",
            "> Các hành động cần thực hiện theo thứ tự ưu tiên:\n",
        ]

        priority = 1

        for sev, label in [("critical", "🔴 CRITICAL — Chặn merge ngay lập tức"),
                            ("high",     "🟠 HIGH — Sửa trước khi merge"),
                            ("medium",   "🟡 MEDIUM — Sửa trong sprint hiện tại"),
                            ("low",      "🔵 LOW — Backlog / cải thiện dần")]:
            sev_issues = [i for i in confirmed if i.agreed_severity == sev]
            if not sev_issues:
                continue

            lines.append(f"\n### {label}\n")
            for issue in sev_issues:
                lines.extend([
                    f"- [ ] **#{priority}** [{issue.issue_id}] {issue.title}",
                    f"  - *File*: `{issue.file_path or 'N/A'}` | *Type*: {issue.issue_type}",
                ])
                if issue.suggestion:
                    lines.append(f"  - *Gợi ý*: {issue.suggestion[:120]}")
                priority += 1

        return "\n".join(lines)

    def _section_statistics(
        self,
        pr_info: dict,
        consensus: ConsensusResult,
        sandbox_results: list[SandboxResult],
        reviewer_result: dict,
        security_result: dict,
        qa_result: dict,
    ) -> str:
        logger.report("  [9/10] Sinh Statistics...")

        sb_suites   = len(sandbox_results)
        sb_pass     = sum(r.passed  for r in sandbox_results)
        sb_fail     = sum(r.failed  for r in sandbox_results)
        sb_err      = sum(r.errors  for r in sandbox_results)
        sb_total    = sum(r.total_tests for r in sandbox_results)
        sb_time     = sum(r.execution_time for r in sandbox_results)

        crit_c = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "critical")
        high_c = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "high")
        med_c  = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "medium")
        low_c  = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "low")

        return f"""---

## 📈 Raw Statistics

<details>
<summary>🔢 Xem thống kê chi tiết</summary>

### Agent Outputs
| Agent | Issues/Results | Score |
|-------|----------------|-------|
| Agent 1 (Reviewer) | {len(reviewer_result.get('issues', []))} issues | {reviewer_result.get('code_quality_score', 0)}/100 |
| Agent 2 (Security) | {len(security_result.get('vulnerabilities', security_result.get('issues', [])))} vulns | {security_result.get('security_score', 0)}/100 |
| Agent 3 (QA) | {len(qa_result.get('test_results', []))} test cases | {qa_result.get('test_coverage_estimate', 0)}% coverage |

### Sandbox Execution
| Metric | Value |
|--------|-------|
| Total Suites | {sb_suites} |
| Total Tests | {sb_total} |
| Passed | {sb_pass} ✅ |
| Failed | {sb_fail} ❌ |
| Errors | {sb_err} 💥 |
| Total Execution Time | {sb_time:.2f}s |

### Discussion Results
| Metric | Value |
|--------|-------|
| Total Issues (trước thảo luận) | {consensus.total_issues_before} |
| Confirmed Issues | {consensus.total_issues_after} |
| False Positives Removed | {len(consensus.false_positives)} |
| FP Rate | {consensus.false_positive_rate}% |
| Discussion Rounds | {len(consensus.discussion_rounds)} |

### Severity Distribution (sau thảo luận)
| Severity | Count | Bar |
|----------|-------|-----|
| 🔴 Critical | {crit_c} | {'█' * crit_c + '░' * max(0, 5 - crit_c)} |
| 🟠 High | {high_c} | {'█' * high_c + '░' * max(0, 5 - high_c)} |
| 🟡 Medium | {med_c} | {'█' * med_c + '░' * max(0, 5 - med_c)} |
| 🔵 Low | {low_c} | {'█' * low_c + '░' * max(0, 5 - low_c)} |

### Sandbox Impact: {consensus.sandbox_impact}

</details>"""

    def _section_footer(self, pr_info: dict) -> str:
        logger.report("  [10/10] Sinh Footer...")
        now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")

        return f"""---

## 📌 Thông tin Báo cáo

| Thông tin | Giá trị |
|-----------|---------|
| **Hệ thống** | DevSecOps Multi-Agent v2.0 (Tuần 8) |
| **Agents** | Reviewer + Security Specialist + QA Agent |
| **Tính năng Tuần 8** | Sandbox Runner + Discussion Orchestrator + Final Report |
| **Thời gian tạo** | {now} |
| **Repository** | `{pr_info.get('repo', 'N/A')}` |
| **PR** | #{pr_info.get('number', '?')} — {pr_info.get('title', 'N/A')} |

---

*🤖 Báo cáo được tạo tự động bởi DevSecOps Multi-Agent System*
*Phát triển bởi nhóm nghiên cứu DevSecOps — Tuần 8*"""

    # ── File I/O ────────────────────────────────────────────────

    def _save_report(self, pr_number: any, content: str) -> Path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"PR{pr_number}_final_report_{ts}.md"
        file_path = self.output_dir / filename

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        logger.success(f"📄 Báo cáo đã lưu: {file_path}")
        return file_path

    def _build_summary(
        self,
        pr_info: dict,
        consensus: ConsensusResult,
        sandbox_results: list[SandboxResult],
    ) -> str:
        crit = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "critical")
        high = sum(1 for i in consensus.confirmed_issues if i.agreed_severity == "high")
        sb_pass = sum(r.passed for r in sandbox_results)
        sb_fail = sum(r.failed + r.errors for r in sandbox_results)

        return (
            f"PR #{pr_info.get('number')}: {len(consensus.confirmed_issues)} issues xác nhận "
            f"({crit} critical, {high} high). "
            f"Sandbox: {sb_pass} passed/{sb_fail} failed. "
            f"Score: {consensus.overall_score}/100. "
            f"Recommendation: {consensus.recommendation}"
        )
