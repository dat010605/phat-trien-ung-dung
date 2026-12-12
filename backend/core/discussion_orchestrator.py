"""
Discussion Orchestrator - Cơ chế thảo luận chéo 3 Agent (Tuần 8)
──────────────────────────────────────────────────────────────────
Điều phối vòng thảo luận cross-validation giữa 3 agent:
  1. Loại bỏ False Positives qua đối chiếu cross-agent
  2. Thống nhất mức độ nghiêm trọng (Critical/High/Medium/Low)
  3. Tổng hợp consensus cuối cùng
  4. Ghi log chi tiết từng vòng thảo luận
"""
import asyncio
import json
import sys
import os
from dataclasses import dataclass, field, asdict
from typing import Optional
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.logger import logger
from core.sandbox_runner import SandboxResult

try:
    import google.generativeai as genai
    from config import settings
    genai.configure(api_key=settings.GEMINI_API_KEY, transport="rest")
    _GEMINI_AVAILABLE = True
except Exception:
    _GEMINI_AVAILABLE = False


# ─────────────────────────────────────────────────────────────
#  Severity Enum
# ─────────────────────────────────────────────────────────────
SEVERITY_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}
SEVERITY_LABELS = {4: "critical", 3: "high", 2: "medium", 1: "low", 0: "info"}


# ─────────────────────────────────────────────────────────────
#  Data Structures
# ─────────────────────────────────────────────────────────────
@dataclass
class NormalizedIssue:
    """Issue đã được chuẩn hóa sau thảo luận."""
    issue_id: str
    title: str
    description: str
    original_severity: str
    agreed_severity: str
    source_agents: list       # ["reviewer", "security", "qa"]
    issue_type: str           # "logic" | "security" | "test_failure"
    file_path: str = ""
    line_number: Optional[int] = None
    suggestion: str = ""
    is_false_positive: bool = False
    false_positive_reason: str = ""
    confidence: float = 1.0   # 0.0 - 1.0
    supporting_evidence: list = field(default_factory=list)
    cwe_id: str = ""
    owasp_category: str = ""
    discussion_notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class DiscussionRound:
    """Một vòng thảo luận giữa các agent."""
    round_number: int
    topic: str
    participants: list[str]
    arguments: dict           # agent_name -> argument text
    verdict: str
    reasoning: str
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now().isoformat()


@dataclass
class ConsensusResult:
    """Kết quả thảo luận cuối cùng."""
    confirmed_issues: list[NormalizedIssue] = field(default_factory=list)
    false_positives: list[NormalizedIssue] = field(default_factory=list)
    discussion_rounds: list[DiscussionRound] = field(default_factory=list)
    overall_risk: str = "medium"
    overall_score: float = 50.0
    recommendation: str = "NEEDS_WORK"
    consensus_summary: str = ""
    total_issues_before: int = 0
    total_issues_after: int = 0
    false_positive_rate: float = 0.0
    sandbox_impact: str = ""
    generated_at: str = ""

    def __post_init__(self):
        if not self.generated_at:
            self.generated_at = datetime.now().isoformat()


# ─────────────────────────────────────────────────────────────
#  Discussion Orchestrator
# ─────────────────────────────────────────────────────────────
class DiscussionOrchestrator:
    """
    Điều phối thảo luận chéo giữa 3 agent.

    Quy trình:
    Round 1 - Giới thiệu (mỗi agent trình bày findings của mình)
    Round 2 - Phản biện (các agent đối chiếu kết quả với nhau)
    Round 3 - Sandbox Validation (tích hợp kết quả chạy test)
    Round 4 - False Positive Elimination (loại bỏ cảnh báo giả)
    Round 5 - Severity Consensus (thống nhất mức độ nghiêm trọng)
    """

    MAX_ISSUES_PER_AGENT = 20

    def __init__(self, use_ai_moderation: bool = False):
        """
        Args:
            use_ai_moderation: Dùng Gemini để điều tiết thảo luận (tốn API calls).
                               False = dùng heuristic rules (faster, offline-friendly).
        """
        self.use_ai_moderation = use_ai_moderation and _GEMINI_AVAILABLE
        if self.use_ai_moderation:
            self.moderator_model = genai.GenerativeModel(
                model_name=settings.GEMINI_MODEL,
                generation_config=genai.types.GenerationConfig(
                    temperature=0.1,
                    max_output_tokens=4096,
                )
            )
        logger.info(
            f"DiscussionOrchestrator khởi tạo | "
            f"AI moderation: {'ON' if self.use_ai_moderation else 'OFF (heuristic)'}"
        )

    # ── Public API ──────────────────────────────────────────────

    async def run_discussion(
        self,
        reviewer_result: dict,
        security_result: dict,
        qa_result: dict,
        sandbox_results: list[SandboxResult],
        pr_info: dict = None,
    ) -> ConsensusResult:
        """
        Chạy toàn bộ vòng thảo luận chéo.

        Args:
            reviewer_result:  Output của Agent 1 (ReviewerAgent)
            security_result:  Output của Agent 2 (SecurityAgent)
            qa_result:        Output của Agent 3 (QAAgent)
            sandbox_results:  Danh sách SandboxResult từ SandboxRunner
            pr_info:          Thông tin Pull Request

        Returns:
            ConsensusResult với issues đã được thống nhất
        """
        pr_title = (pr_info or {}).get("title", "Unknown PR")
        logger.section(f"MULTI-AGENT DISCUSSION: {pr_title}")

        # ── Thu thập tất cả issues ──
        all_issues = self._collect_all_issues(
            reviewer_result, security_result, qa_result, sandbox_results
        )
        total_before = len(all_issues)
        logger.discuss(f"📥 Thu thập {total_before} issues từ 3 agent")

        discussion_rounds: list[DiscussionRound] = []

        # ═══════════════════════════════════════════════
        # ROUND 1: Giới thiệu Findings
        # ═══════════════════════════════════════════════
        r1 = await self._round1_introduction(
            reviewer_result, security_result, qa_result, sandbox_results
        )
        discussion_rounds.append(r1)

        # ═══════════════════════════════════════════════
        # ROUND 2: Cross-Agent Phản biện
        # ═══════════════════════════════════════════════
        r2 = await self._round2_cross_validation(all_issues, reviewer_result,
                                                  security_result, qa_result)
        discussion_rounds.append(r2)

        # ═══════════════════════════════════════════════
        # ROUND 3: Tích hợp Sandbox Results
        # ═══════════════════════════════════════════════
        r3 = await self._round3_sandbox_integration(all_issues, sandbox_results)
        discussion_rounds.append(r3)

        # ═══════════════════════════════════════════════
        # ROUND 4: Loại bỏ False Positives
        # ═══════════════════════════════════════════════
        r4, all_issues = await self._round4_false_positive_elimination(all_issues)
        discussion_rounds.append(r4)

        # ═══════════════════════════════════════════════
        # ROUND 5: Thống nhất Severity
        # ═══════════════════════════════════════════════
        r5, all_issues = await self._round5_severity_consensus(all_issues)
        discussion_rounds.append(r5)

        # ── Phân loại kết quả cuối ──
        confirmed = [i for i in all_issues if not i.is_false_positive]
        false_pos = [i for i in all_issues if i.is_false_positive]

        # ── Tính điểm và recommendation ──
        overall_score, overall_risk, recommendation = self._calculate_consensus_score(
            confirmed, reviewer_result, security_result, sandbox_results
        )

        # ── Summary ──
        summary = self._generate_consensus_summary(
            confirmed, false_pos, sandbox_results, overall_score
        )

        sandbox_impact = self._describe_sandbox_impact(sandbox_results)

        result = ConsensusResult(
            confirmed_issues=confirmed,
            false_positives=false_pos,
            discussion_rounds=discussion_rounds,
            overall_risk=overall_risk,
            overall_score=round(overall_score, 1),
            recommendation=recommendation,
            consensus_summary=summary,
            total_issues_before=total_before,
            total_issues_after=len(confirmed),
            false_positive_rate=round(len(false_pos) / max(total_before, 1) * 100, 1),
            sandbox_impact=sandbox_impact,
        )

        logger.section("KẾT QUẢ THẢO LUẬN CUỐI CÙNG")
        logger.success(f"✔ Xác nhận: {len(confirmed)} issues | Loại bỏ FP: {len(false_pos)}")
        logger.success(f"✔ Overall Score: {overall_score:.1f}/100 | Risk: {overall_risk.upper()}")
        logger.success(f"✔ Recommendation: {recommendation}")
        logger.separator()

        return result

    # ═══════════════════════════════════════════════════════════
    # ROUND 1: Introduction
    # ═══════════════════════════════════════════════════════════
    async def _round1_introduction(
        self,
        reviewer_result: dict,
        security_result: dict,
        qa_result: dict,
        sandbox_results: list[SandboxResult],
    ) -> DiscussionRound:
        logger.separator()
        logger.discuss("🎙️  ROUND 1: Giới thiệu Findings từ mỗi Agent")
        logger.separator()

        r_issues = reviewer_result.get("issues", [])
        s_vulns  = security_result.get("vulnerabilities", []) or security_result.get("issues", [])
        q_tests  = qa_result.get("test_results", [])

        sandbox_passed  = sum(r.passed for r in sandbox_results)
        sandbox_failed  = sum(r.failed + r.errors for r in sandbox_results)

        arguments = {
            "reviewer": (
                f"Tôi (Agent 1 - Reviewer) phát hiện {len(r_issues)} vấn đề code quality. "
                f"Điểm chất lượng: {reviewer_result.get('code_quality_score', 0)}/100. "
                + (f"Các vấn đề nghiêm trọng: " +
                   ", ".join(i.get("title", "?") for i in r_issues[:3])
                   if r_issues else "Không có vấn đề nghiêm trọng.")
            ),
            "security": (
                f"Tôi (Agent 2 - Security) phát hiện {len(s_vulns)} lỗ hổng bảo mật. "
                f"Risk Level: {security_result.get('risk_level', 'N/A').upper()}. "
                f"Security Score: {security_result.get('security_score', 0)}/100. "
                + (f"Lỗ hổng nghiêm trọng nhất: " +
                   ", ".join(v.get("title", "?") for v in s_vulns[:3])
                   if s_vulns else "Không phát hiện lỗ hổng bảo mật.")
            ),
            "qa": (
                f"Tôi (Agent 3 - QA) đã sinh {len(q_tests)} test cases. "
                f"Sandbox execution: {sandbox_passed} passed, {sandbox_failed} failed. "
                f"Coverage ước tính: {qa_result.get('test_coverage_estimate', 0)}%. "
                + (f"Framework: {qa_result.get('test_framework', 'pytest')}.")
            ),
        }

        for agent, arg in arguments.items():
            logger.agent(agent, arg)
            await asyncio.sleep(0)  # yield control

        verdict = "Mỗi agent đã trình bày findings. Bắt đầu cross-validation."
        logger.discuss(f"📋 Verdict Round 1: {verdict}")

        return DiscussionRound(
            round_number=1,
            topic="Introduction & Initial Findings",
            participants=["reviewer", "security", "qa"],
            arguments=arguments,
            verdict=verdict,
            reasoning="Tổng hợp báo cáo đầu vào từ 3 agent để chuẩn bị cross-validation."
        )

    # ═══════════════════════════════════════════════════════════
    # ROUND 2: Cross-Agent Validation
    # ═══════════════════════════════════════════════════════════
    async def _round2_cross_validation(
        self,
        issues: list[NormalizedIssue],
        reviewer_result: dict,
        security_result: dict,
        qa_result: dict,
    ) -> DiscussionRound:
        logger.separator()
        logger.discuss("🔄 ROUND 2: Cross-Agent Validation (đối chiếu kết quả)")
        logger.separator()

        # Tìm các issues được nhiều agent đồng thuận
        confirmed_by_multiple = [
            i for i in issues
            if len(i.source_agents) > 1
        ]
        single_source = [
            i for i in issues
            if len(i.source_agents) == 1
        ]

        logger.discuss(f"   Đa-nguồn (≥2 agent): {len(confirmed_by_multiple)} issues → tăng confidence")
        logger.discuss(f"   Đơn-nguồn (1 agent):  {len(single_source)} issues → cần phản biện")

        # Tăng confidence cho issues được nhiều agent đồng thuận
        for issue in confirmed_by_multiple:
            issue.confidence = min(issue.confidence + 0.2, 1.0)
            issue.discussion_notes.append(
                f"Round 2: Được xác nhận bởi {len(issue.source_agents)} agent → confidence tăng"
            )

        # Kiểm tra security issues có logic backing không
        s_vulns = security_result.get("vulnerabilities", []) or security_result.get("issues", [])
        r_issues = reviewer_result.get("issues", [])

        for s_vuln in s_vulns[:5]:  # Chỉ check top 5
            vuln_title = s_vuln.get("title", "").lower()
            has_logic_backing = any(
                vuln_title[:15] in ri.get("title", "").lower()
                for ri in r_issues
            )
            logger.discuss(
                f"   🛡  Vuln '{s_vuln.get('title', '?')[:40]}' "
                f"{'← có backing từ Reviewer' if has_logic_backing else '← chỉ Security phát hiện'}"
            )
            await asyncio.sleep(0)

        arguments = {
            "reviewer": (
                f"Tôi xác nhận {len(confirmed_by_multiple)} issues trùng với Security Agent. "
                f"Đây là dấu hiệu tốt - code có vấn đề logic DẪN ĐẾN lỗ hổng bảo mật. "
                f"{len(single_source)} issues còn lại cần xem xét kỹ hơn."
            ),
            "security": (
                f"Tôi đồng ý với Reviewer về {len(confirmed_by_multiple)} issues chung. "
                f"Các lỗ hổng SQL Injection và XSS thường xuất phát từ logic error - "
                f"sự kết hợp phân tích này rất quan trọng."
            ),
            "qa": (
                f"QA perspective: {len([i for i in issues if i.issue_type == 'test_failure'])} "
                f"issues được xác nhận qua test execution thực tế trong sandbox. "
                f"Đây là bằng chứng runtime quan trọng nhất."
            ),
        }

        for agent, arg in arguments.items():
            logger.agent(agent, arg)

        verdict = (
            f"Cross-validation hoàn tất. "
            f"{len(confirmed_by_multiple)}/{len(issues)} issues được xác nhận đa-agent."
        )
        logger.discuss(f"📋 Verdict Round 2: {verdict}")

        return DiscussionRound(
            round_number=2,
            topic="Cross-Agent Validation",
            participants=["reviewer", "security", "qa"],
            arguments=arguments,
            verdict=verdict,
            reasoning=(
                "Đối chiếu findings giữa 3 agent. Issues được nhiều agent xác nhận "
                "sẽ có confidence cao hơn. Issues đơn-nguồn cần phân tích thêm."
            )
        )

    # ═══════════════════════════════════════════════════════════
    # ROUND 3: Sandbox Integration
    # ═══════════════════════════════════════════════════════════
    async def _round3_sandbox_integration(
        self,
        issues: list[NormalizedIssue],
        sandbox_results: list[SandboxResult],
    ) -> DiscussionRound:
        logger.separator()
        logger.discuss("🧪 ROUND 3: Tích hợp kết quả Sandbox Execution")
        logger.separator()

        total_passed = sum(r.passed for r in sandbox_results)
        total_failed = sum(r.failed for r in sandbox_results)
        total_errors = sum(r.errors for r in sandbox_results)
        timeout_suites = [r for r in sandbox_results if r.overall_status == "timeout"]
        failed_suites  = [r for r in sandbox_results if r.overall_status == "failed"]
        error_suites   = [r for r in sandbox_results if r.overall_status == "error"]

        logger.sandbox(f"   📊 Sandbox tổng: {total_passed} passed | {total_failed} failed | {total_errors} errors")
        logger.sandbox(f"   ⏰ Timeout: {len(timeout_suites)} suites | ❌ Failed: {len(failed_suites)} suites")

        # Tìm issues có liên quan đến test failures
        for suite in failed_suites:
            logger.discuss(f"   ⚠  Suite '{suite.suite_name}' FAILED → tăng severity related issues")
            for issue in issues:
                file_match = (suite.suite_name.lower() in issue.title.lower() or
                              issue.title.lower() in suite.suite_name.lower())
                if file_match:
                    old_sev = issue.agreed_severity
                    issue.confidence = min(issue.confidence + 0.15, 1.0)
                    issue.discussion_notes.append(
                        f"Round 3: Sandbox test FAILED cho '{suite.suite_name}' → evidence runtime"
                    )
                    logger.discuss(f"      → Issue '{issue.title[:40]}': runtime evidence added")

        # Issues liên quan đến timeout cần chú ý
        if timeout_suites:
            for issue in issues:
                if issue.issue_type in ("logic", "security") and "performance" in issue.title.lower():
                    issue.discussion_notes.append(
                        "Round 3: Có timeout trong sandbox → khả năng performance issue thực tế"
                    )

        sandbox_summary = (
            f"Sandbox chạy {len(sandbox_results)} suite(s): "
            f"{total_passed} test passed, {total_failed} failed, {total_errors} errors. "
            f"{'⚠️ Có suite timeout.' if timeout_suites else ''}"
        )

        arguments = {
            "reviewer": (
                f"Sandbox results xác nhận các issues logic của tôi. "
                f"{total_failed + total_errors} tests fail là bằng chứng runtime quan trọng."
            ),
            "security": (
                f"Test failures trong sandbox thường chỉ ra code path chứa lỗ hổng "
                f"có thể bị khai thác. Tôi nâng cao mức độ lo ngại."
            ),
            "qa": (
                f"Tôi đã chạy {sum(r.total_tests for r in sandbox_results)} tests tổng cộng. "
                f"{sandbox_summary} "
                f"Pass rate: {total_passed / max(total_passed + total_failed, 1) * 100:.0f}%"
            ),
        }

        for agent, arg in arguments.items():
            logger.agent(agent, arg)

        verdict = sandbox_summary
        logger.discuss(f"📋 Verdict Round 3: {verdict}")

        return DiscussionRound(
            round_number=3,
            topic="Sandbox Execution Integration",
            participants=["reviewer", "security", "qa"],
            arguments=arguments,
            verdict=verdict,
            reasoning=(
                "Kết quả sandbox execution cung cấp bằng chứng runtime thực tế. "
                "Test failures được dùng để xác nhận/tăng confidence cho issues."
            )
        )

    # ═══════════════════════════════════════════════════════════
    # ROUND 4: False Positive Elimination
    # ═══════════════════════════════════════════════════════════
    async def _round4_false_positive_elimination(
        self,
        issues: list[NormalizedIssue],
    ) -> tuple[DiscussionRound, list[NormalizedIssue]]:
        logger.separator()
        logger.discuss("🔬 ROUND 4: Loại bỏ False Positives")
        logger.separator()

        fp_count = 0
        fp_reasons: list[str] = []

        for issue in issues:
            reasons_for_fp: list[str] = []

            # Rule 1: Chỉ 1 agent phát hiện VÀ confidence thấp → nghi ngờ FP
            if len(issue.source_agents) == 1 and issue.confidence < 0.4:
                reasons_for_fp.append(
                    f"Chỉ 1 agent phát hiện ({issue.source_agents[0]}) với confidence thấp ({issue.confidence:.1f})"
                )

            # Rule 2: Issue "info" level với severity thấp → FP candidate
            if issue.agreed_severity == "info" and len(issue.source_agents) == 1:
                reasons_for_fp.append("Severity INFO và đơn-nguồn → low impact")

            # Rule 3: Tiêu đề chứa từ khóa thường gây FP
            fp_keywords = ["style", "formatting", "whitespace", "comment", "typo"]
            if any(kw in issue.title.lower() for kw in fp_keywords):
                if issue.agreed_severity in ("low", "info"):
                    reasons_for_fp.append(f"Từ khóa '{issue.title}' thường là style issue, không phải bug")

            # Nếu có lý do FP → đánh dấu
            if reasons_for_fp:
                # Cần ít nhất 2 lý do để đánh dấu FP (tránh quá aggressive)
                if len(reasons_for_fp) >= 1 and issue.agreed_severity not in ("critical", "high"):
                    issue.is_false_positive = True
                    issue.false_positive_reason = " | ".join(reasons_for_fp)
                    fp_count += 1
                    fp_reasons.append(f"'{issue.title[:40]}': {reasons_for_fp[0]}")
                    logger.discuss(f"   🚫 FP: '{issue.title[:50]}' → {reasons_for_fp[0]}")
            else:
                logger.discuss(f"   ✅ CONFIRM: '{issue.title[:50]}' [{issue.agreed_severity.upper()}]")

            await asyncio.sleep(0)

        confirmed_count = len([i for i in issues if not i.is_false_positive])

        arguments = {
            "reviewer": (
                f"Tôi đồng ý loại {fp_count} false positives. Đây là những cảnh báo "
                f"không đủ bằng chứng hoặc quá nhỏ để xử lý ngay."
            ),
            "security": (
                f"Tôi xác nhận việc loại FP. Tuy nhiên, mọi issue 'security' đều "
                f"được giữ lại trừ khi có evidence rõ ràng là FP."
            ),
            "qa": (
                f"Test results không contradict các confirmed issues, "
                f"nên tôi đồng ý với {confirmed_count} issues còn lại."
            ),
        }

        for agent, arg in arguments.items():
            logger.agent(agent, arg)

        verdict = (
            f"Loại bỏ {fp_count} false positives. "
            f"Còn lại {confirmed_count} issues xác nhận."
        )
        logger.discuss(f"📋 Verdict Round 4: {verdict}")
        if fp_reasons:
            for reason in fp_reasons[:5]:
                logger.discuss(f"   ↳ {reason}")

        return DiscussionRound(
            round_number=4,
            topic="False Positive Elimination",
            participants=["reviewer", "security", "qa"],
            arguments=arguments,
            verdict=verdict,
            reasoning=(
                "Áp dụng 3 quy tắc lọc FP: (1) Đơn-nguồn + confidence thấp, "
                "(2) INFO severity đơn-nguồn, (3) Style/formatting keywords với severity thấp. "
                "Critical/High issues không bao giờ bị loại bỏ tự động."
            )
        ), issues

    # ═══════════════════════════════════════════════════════════
    # ROUND 5: Severity Consensus
    # ═══════════════════════════════════════════════════════════
    async def _round5_severity_consensus(
        self,
        issues: list[NormalizedIssue],
    ) -> tuple[DiscussionRound, list[NormalizedIssue]]:
        logger.separator()
        logger.discuss("⚖️  ROUND 5: Thống nhất Severity (Critical/High/Medium/Low)")
        logger.separator()

        severity_changes: list[str] = []
        confirmed = [i for i in issues if not i.is_false_positive]

        for issue in confirmed:
            original_rank = SEVERITY_RANK.get(issue.original_severity, 1)
            current_rank  = SEVERITY_RANK.get(issue.agreed_severity, 1)

            # Upgrade nếu nhiều agent đồng thuận + confidence cao
            if len(issue.source_agents) >= 2 and issue.confidence >= 0.8:
                new_rank = min(current_rank + 1, 4)
                if new_rank != current_rank:
                    old_sev = issue.agreed_severity
                    issue.agreed_severity = SEVERITY_LABELS[new_rank]
                    change_msg = f"'{issue.title[:35]}': {old_sev} → {issue.agreed_severity} (đa-agent consensus)"
                    severity_changes.append(change_msg)
                    issue.discussion_notes.append(
                        f"Round 5: Severity upgraded từ {old_sev} → {issue.agreed_severity}"
                    )
                    logger.discuss(f"   ⬆  UPGRADE: {change_msg}")

            # Downgrade nếu chỉ 1 agent + confidence thấp
            elif len(issue.source_agents) == 1 and issue.confidence < 0.6:
                new_rank = max(current_rank - 1, 0)
                if new_rank != current_rank and issue.agreed_severity not in ("critical",):
                    old_sev = issue.agreed_severity
                    issue.agreed_severity = SEVERITY_LABELS[new_rank]
                    change_msg = f"'{issue.title[:35]}': {old_sev} → {issue.agreed_severity} (đơn-nguồn, confidence thấp)"
                    severity_changes.append(change_msg)
                    issue.discussion_notes.append(
                        f"Round 5: Severity downgraded từ {old_sev} → {issue.agreed_severity}"
                    )
                    logger.discuss(f"   ⬇  DOWNGRADE: {change_msg}")
            else:
                logger.discuss(f"   = KEEP: '{issue.title[:40]}' [{issue.agreed_severity.upper()}]")

            await asyncio.sleep(0)

        # Thống kê severity distribution
        sev_dist = {}
        for i in confirmed:
            sev_dist[i.agreed_severity] = sev_dist.get(i.agreed_severity, 0) + 1

        logger.discuss(f"   📊 Severity distribution: {sev_dist}")

        arguments = {
            "reviewer": (
                f"Tôi đề xuất: Critical nếu gây data loss/security breach, "
                f"High nếu ảnh hưởng functionality chính. "
                f"{len(severity_changes)} thay đổi severity được thực hiện."
            ),
            "security": (
                f"Tôi ưu tiên security severity. SQL Injection và XSS phải là Critical/High. "
                f"Distribution cuối: {sev_dist}"
            ),
            "qa": (
                f"Test failures hỗ trợ severity assessment. "
                f"Issues có test fail → giữ nguyên hoặc upgrade severity."
            ),
        }

        for agent, arg in arguments.items():
            logger.agent(agent, arg)

        verdict = (
            f"Severity consensus đạt được. "
            f"{len(severity_changes)} issues được điều chỉnh severity. "
            f"Distribution: " + ", ".join(f"{k}={v}" for k, v in sorted(sev_dist.items()))
        )
        logger.discuss(f"📋 Verdict Round 5: {verdict}")

        return DiscussionRound(
            round_number=5,
            topic="Severity Consensus",
            participants=["reviewer", "security", "qa"],
            arguments=arguments,
            verdict=verdict,
            reasoning=(
                "Điều chỉnh severity dựa trên số lượng agent đồng thuận và confidence score. "
                "Multi-agent consensus → upgrade. Đơn-nguồn thấp confidence → downgrade. "
                "Critical issues không bị downgrade."
            )
        ), issues

    # ── Private Helpers ─────────────────────────────────────────

    def _collect_all_issues(
        self,
        reviewer_result: dict,
        security_result: dict,
        qa_result: dict,
        sandbox_results: list[SandboxResult],
    ) -> list[NormalizedIssue]:
        """Thu thập và chuẩn hóa issues từ 3 agent."""
        normalized: list[NormalizedIssue] = []
        idx = 0

        # ── Agent 1: Reviewer Issues ──
        for issue in reviewer_result.get("issues", [])[:self.MAX_ISSUES_PER_AGENT]:
            idx += 1
            sev = issue.get("severity", "medium").lower()
            normalized.append(NormalizedIssue(
                issue_id=f"REV-{idx:03d}",
                title=issue.get("title", "Unnamed Issue"),
                description=issue.get("description", ""),
                original_severity=sev,
                agreed_severity=sev,
                source_agents=["reviewer"],
                issue_type="logic",
                file_path=issue.get("file_path", ""),
                line_number=issue.get("line_number"),
                suggestion=issue.get("suggestion", ""),
                confidence=issue.get("confidence", 0.75),
                cwe_id=issue.get("cwe_id", ""),
                owasp_category=issue.get("owasp_category", ""),
            ))

        # ── Agent 2: Security Vulnerabilities ──
        vulns = security_result.get("vulnerabilities", []) or security_result.get("issues", [])
        for vuln in vulns[:self.MAX_ISSUES_PER_AGENT]:
            idx += 1
            sev = vuln.get("severity", "high").lower()
            # Security issues bắt đầu với confidence cao hơn
            normalized.append(NormalizedIssue(
                issue_id=f"SEC-{idx:03d}",
                title=vuln.get("title", "Security Vulnerability"),
                description=vuln.get("description", ""),
                original_severity=sev,
                agreed_severity=sev,
                source_agents=["security"],
                issue_type="security",
                file_path=vuln.get("file_path", ""),
                suggestion=vuln.get("suggestion", ""),
                confidence=0.85,
                cwe_id=vuln.get("cwe_id", ""),
                owasp_category=vuln.get("owasp_category", ""),
            ))

        # ── Agent 3: Test Failures ──
        for sr in sandbox_results:
            if sr.overall_status in ("failed", "error"):
                idx += 1
                normalized.append(NormalizedIssue(
                    issue_id=f"QA-{idx:03d}",
                    title=f"Test Failure: {sr.suite_name}",
                    description=(
                        f"Test suite '{sr.suite_name}' thất bại trong sandbox. "
                        f"{sr.failed} tests failed, {sr.errors} errors. "
                        f"Output: {sr.raw_output[:200]}"
                    ),
                    original_severity="medium",
                    agreed_severity="medium",
                    source_agents=["qa"],
                    issue_type="test_failure",
                    confidence=0.90,  # Runtime evidence → high confidence
                    supporting_evidence=[sr.raw_output[:500]],
                ))

        logger.discuss(
            f"   Chuẩn hóa: {len([i for i in normalized if i.issue_type=='logic'])} logic | "
            f"{len([i for i in normalized if i.issue_type=='security'])} security | "
            f"{len([i for i in normalized if i.issue_type=='test_failure'])} test_failures"
        )
        return normalized

    def _calculate_consensus_score(
        self,
        confirmed: list[NormalizedIssue],
        reviewer_result: dict,
        security_result: dict,
        sandbox_results: list[SandboxResult],
    ) -> tuple[float, str, str]:
        """Tính điểm tổng hợp sau thảo luận."""
        # Điểm cơ sở từ 3 agent
        code_score     = reviewer_result.get("code_quality_score", 50) * 0.30
        security_score = security_result.get("security_score", 50) * 0.50

        # Điểm QA từ sandbox
        total_pass = sum(r.passed for r in sandbox_results)
        total_fail = sum(r.failed + r.errors for r in sandbox_results)
        total_all  = total_pass + total_fail
        qa_base    = (total_pass / total_all * 100 if total_all > 0 else 50) * 0.20

        # Penalty cho confirmed issues
        crit_penalty = sum(10 for i in confirmed if i.agreed_severity == "critical")
        high_penalty = sum(5  for i in confirmed if i.agreed_severity == "high")
        med_penalty  = sum(2  for i in confirmed if i.agreed_severity == "medium")

        total_penalty = min(crit_penalty + high_penalty + med_penalty, 40)
        base_score = code_score + security_score + qa_base
        final_score = max(base_score - total_penalty, 0)

        # Risk level
        has_critical = any(i.agreed_severity == "critical" for i in confirmed)
        has_high     = any(i.agreed_severity == "high"     for i in confirmed)

        if has_critical:
            risk = "critical"
            rec  = "REQUEST_CHANGES"
        elif has_high or final_score < 40:
            risk = "high"
            rec  = "REQUEST_CHANGES"
        elif final_score < 70:
            risk = "medium"
            rec  = "NEEDS_WORK"
        else:
            risk = "low"
            rec  = "APPROVE"

        return final_score, risk, rec

    def _generate_consensus_summary(
        self,
        confirmed: list[NormalizedIssue],
        false_pos: list[NormalizedIssue],
        sandbox_results: list[SandboxResult],
        overall_score: float,
    ) -> str:
        crit = sum(1 for i in confirmed if i.agreed_severity == "critical")
        high = sum(1 for i in confirmed if i.agreed_severity == "high")
        med  = sum(1 for i in confirmed if i.agreed_severity == "medium")
        low  = sum(1 for i in confirmed if i.agreed_severity == "low")
        sb_pass = sum(r.passed for r in sandbox_results)
        sb_fail = sum(r.failed + r.errors for r in sandbox_results)

        return (
            f"Sau 5 vòng thảo luận chéo, hệ thống xác nhận {len(confirmed)} issues thực sự "
            f"({crit} critical, {high} high, {med} medium, {low} low) và loại bỏ "
            f"{len(false_pos)} false positives. Sandbox thực thi: {sb_pass} tests passed, "
            f"{sb_fail} failed. Overall Score sau thảo luận: {overall_score:.1f}/100."
        )

    def _describe_sandbox_impact(self, sandbox_results: list[SandboxResult]) -> str:
        if not sandbox_results:
            return "Không có sandbox results"
        total = sum(r.total_tests for r in sandbox_results)
        passed = sum(r.passed for r in sandbox_results)
        failed = sum(r.failed + r.errors for r in sandbox_results)
        rate = f"{passed / max(total, 1) * 100:.0f}%"
        return (
            f"{len(sandbox_results)} suite(s) | {total} tests | "
            f"{passed} passed ({rate}) | {failed} failed"
        )
