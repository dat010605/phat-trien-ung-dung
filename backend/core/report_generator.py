"""
Report Generator - Tổng hợp kết quả 3 agent thành báo cáo Markdown
"""
from datetime import datetime


class ReportGenerator:
    """Tạo báo cáo tổng hợp dạng Markdown"""

    def _get_recommendation(self, overall_score: float, has_critical: bool) -> str:
        if has_critical or overall_score < 40:
            return "REQUEST_CHANGES"
        elif overall_score < 70:
            return "NEEDS_WORK"
        else:
            return "APPROVE"

    def _score_emoji(self, score: float) -> str:
        if score >= 80: return "🟢"
        elif score >= 60: return "🟡"
        elif score >= 40: return "🟠"
        else: return "🔴"

    def generate(self, pr_info: dict, reviewer_result: dict,
                 security_result: dict, qa_result: dict,
                 overall_score: float) -> dict:
        """Sinh báo cáo tổng hợp"""

        reviewer_issues = reviewer_result.get("issues", [])
        security_vulns = security_result.get("vulnerabilities", [])
        all_issues = reviewer_issues + security_result.get("issues", [])
        has_critical = any(i.get("severity") == "critical" for i in all_issues)

        recommendation = self._get_recommendation(overall_score, has_critical)
        rec_text = {
            "APPROVE": "✅ APPROVE - Code sẵn sàng merge",
            "NEEDS_WORK": "🟡 NEEDS WORK - Cần cải thiện trước khi merge",
            "REQUEST_CHANGES": "❌ REQUEST CHANGES - Phải sửa lỗi nghiêm trọng trước"
        }[recommendation]

        tests_passed = qa_result.get("tests_passed", 0)
        tests_failed = qa_result.get("tests_failed", 0)
        total_tests = tests_passed + tests_failed

        # === Tóm tắt ngắn ===
        summary = (
            f"PR #{pr_info.get('number')}: {len(all_issues)} vấn đề được phát hiện "
            f"({sum(1 for i in all_issues if i.get('severity')=='critical')} critical, "
            f"{sum(1 for i in all_issues if i.get('severity')=='high')} high). "
            f"Score: {overall_score}/100. {rec_text.split(' - ')[1]}"
        )

        # === Báo cáo đầy đủ dạng Markdown ===
        report_lines = [
            f"# 🤖 DevSecOps Multi-Agent Report",
            f"",
            f"> **Pull Request #{pr_info.get('number')}**: {pr_info.get('title', '')}",
            f"> **Author**: {pr_info.get('author', '')} | **Repo**: {pr_info.get('repo', '')}",
            f"> **Thời gian**: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
            f"",
            f"---",
            f"",
            f"## 📊 Kết quả Tổng hợp",
            f"",
            f"| Tiêu chí | Điểm | Trạng thái |",
            f"|---|---|---|",
            f"| 🔍 Code Quality (Reviewer) | {reviewer_result.get('code_quality_score', 0)}/100 | {self._score_emoji(reviewer_result.get('code_quality_score', 0))} |",
            f"| 🛡️ Security Score | {security_result.get('security_score', 0)}/100 | {self._score_emoji(security_result.get('security_score', 0))} |",
            f"| 🧪 Tests | {tests_passed}/{total_tests} passed | {'✅' if tests_failed == 0 else '❌'} |",
            f"| **Overall Score** | **{overall_score}/100** | {self._score_emoji(overall_score)} |",
            f"",
            f"### 🎯 Kết luận: {rec_text}",
            f"",
            f"---",
            f"",
            f"## 🔍 Agent 1: Code Reviewer",
            f"",
            f"**Tóm tắt**: {reviewer_result.get('summary', 'N/A')}",
            f"",
        ]

        if reviewer_issues:
            report_lines.append(f"**{len(reviewer_issues)} vấn đề logic được phát hiện:**")
            report_lines.append("")
            for i, issue in enumerate(reviewer_issues, 1):
                sev_emoji = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🔵", "info": "⚪"}.get(issue.get("severity", "info"), "⚪")
                report_lines.extend([
                    f"### {sev_emoji} Issue #{i}: {issue.get('title', '')}",
                    f"- **Severity**: `{issue.get('severity', 'N/A').upper()}`",
                    f"- **File**: `{issue.get('file_path', 'N/A')}`",
                    f"- **Dòng**: {issue.get('line_number', 'N/A')}",
                    f"- **Mô tả**: {issue.get('description', '')}",
                    f"- **Gợi ý**: {issue.get('suggestion', '')}",
                    f"",
                ])

        if reviewer_result.get("positive_notes"):
            report_lines.append("**✨ Điểm tốt:**")
            for note in reviewer_result["positive_notes"]:
                report_lines.append(f"- {note}")
            report_lines.append("")

        report_lines.extend([
            f"---",
            f"",
            f"## 🛡️ Agent 2: Security Specialist",
            f"",
            f"**Tóm tắt**: {security_result.get('summary', 'N/A')}",
            f"**Risk Level**: `{security_result.get('risk_level', 'N/A').upper()}`",
            f"",
        ])

        if security_vulns:
            report_lines.append(f"**{len(security_vulns)} lỗ hổng bảo mật được phát hiện:**")
            report_lines.append("")
            for i, vuln in enumerate(security_vulns, 1):
                sev_emoji = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🔵"}.get(vuln.get("severity", "low"), "⚪")
                report_lines.extend([
                    f"### {sev_emoji} Vuln #{i}: {vuln.get('title', '')}",
                    f"- **CWE**: `{vuln.get('cwe_id', 'N/A')}` | **OWASP**: {vuln.get('owasp_category', 'N/A')}",
                    f"- **Severity**: `{vuln.get('severity', 'N/A').upper()}`",
                    f"- **File**: `{vuln.get('file_path', 'N/A')}`",
                    f"- **Mô tả**: {vuln.get('description', '')}",
                    f"- **Attack Scenario**: {vuln.get('attack_scenario', 'N/A')}",
                    f"- **Khắc phục**: {vuln.get('suggestion', '')}",
                    f"",
                ])

        report_lines.extend([
            f"---",
            f"",
            f"## 🧪 Agent 3: QA Agent",
            f"",
            f"**Tóm tắt**: {qa_result.get('summary', 'N/A')}",
            f"**Coverage ước tính**: {qa_result.get('test_coverage_estimate', 0)}%",
            f"",
            f"**Kết quả Tests**: {tests_passed} ✅ passed | {tests_failed} ❌ failed",
            f"",
        ])

        for test in qa_result.get("test_results", [])[:5]:  # Hiện tối đa 5 tests
            status_emoji = "✅" if test.get("status") == "passed" else "❌"
            report_lines.append(f"- {status_emoji} `{test.get('test_name', 'unknown')}` ({test.get('execution_time', 0)}s)")

        report_lines.extend([
            f"",
            f"---",
            f"",
            f"*Report được tạo tự động bởi DevSecOps Multi-Agent System*",
        ])

        return {
            "summary": summary,
            "full_report": "\n".join(report_lines),
            "recommendation": recommendation
        }
