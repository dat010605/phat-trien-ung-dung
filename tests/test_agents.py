"""
Unit Tests — DevSecOps Multi-Agent System (Tuần 4)
Kiểm tra các thành phần cốt lõi: prompts, report generator, score calculator
"""
import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))


# ─────────────────────────────────────────────────────────────────
# Test 1: Prompt Engineering Module (core/prompts.py)
# ─────────────────────────────────────────────────────────────────
class TestPromptsModule:
    """Kiểm tra module Prompt Engineering (Tuần 4)"""

    def test_reviewer_prompt_loaded(self):
        """Reviewer System Prompt phải tồn tại và đủ dài (> 500 ký tự)"""
        from core.prompts import REVIEWER_SYSTEM_PROMPT
        assert isinstance(REVIEWER_SYSTEM_PROMPT, str)
        assert len(REVIEWER_SYSTEM_PROMPT) > 500, "Prompt quá ngắn"

    def test_security_prompt_loaded(self):
        """Security System Prompt phải chứa OWASP categories"""
        from core.prompts import SECURITY_SYSTEM_PROMPT
        assert "OWASP" in SECURITY_SYSTEM_PROMPT
        assert "SQL Injection" in SECURITY_SYSTEM_PROMPT
        assert "XSS" in SECURITY_SYSTEM_PROMPT
        assert "CWE" in SECURITY_SYSTEM_PROMPT

    def test_qa_prompt_loaded(self):
        """QA System Prompt phải đề cập pytest và Jest"""
        from core.prompts import QA_SYSTEM_PROMPT
        assert "pytest" in QA_SYSTEM_PROMPT
        assert "Jest" in QA_SYSTEM_PROMPT
        assert "AAA" in QA_SYSTEM_PROMPT

    def test_cwe_knowledge_base_structure(self):
        """CWE Knowledge Base phải có đủ fields và ít nhất 5 entries"""
        from core.prompts import CWE_FAQ_KNOWLEDGE_BASE
        assert len(CWE_FAQ_KNOWLEDGE_BASE) >= 5

        required_fields = ["category", "question", "answer", "related_cwe",
                           "example_bad", "example_good"]
        for cwe_id, entry in CWE_FAQ_KNOWLEDGE_BASE.items():
            for field in required_fields:
                assert field in entry, f"CWE {cwe_id} thiếu field '{field}'"
            assert entry["answer"], f"CWE {cwe_id} có answer rỗng"

    def test_cwe_knowledge_base_has_top_vulns(self):
        """CWE KB phải có SQL Injection, XSS, Command Injection"""
        from core.prompts import CWE_FAQ_KNOWLEDGE_BASE
        assert "CWE-89" in CWE_FAQ_KNOWLEDGE_BASE, "Thiếu SQL Injection (CWE-89)"
        assert "CWE-79" in CWE_FAQ_KNOWLEDGE_BASE, "Thiếu XSS (CWE-79)"
        assert "CWE-78" in CWE_FAQ_KNOWLEDGE_BASE, "Thiếu Command Injection (CWE-78)"
        assert "CWE-352" in CWE_FAQ_KNOWLEDGE_BASE, "Thiếu CSRF (CWE-352)"

    def test_security_prompt_has_owasp_top10(self):
        """Security prompt phải đề cập ít nhất A01-A05 (OWASP 2021)"""
        from core.prompts import SECURITY_SYSTEM_PROMPT
        for category in ["A01", "A02", "A03", "A04", "A05"]:
            assert category in SECURITY_SYSTEM_PROMPT, \
                f"Security prompt thiếu OWASP {category}"

    def test_task_templates_have_placeholders(self):
        """Task templates phải có các placeholder để format"""
        from core.prompts import (
            REVIEWER_TASK_TEMPLATE,
            SECURITY_TASK_TEMPLATE,
            QA_TASK_TEMPLATE,
        )
        assert "{pr_title}" in REVIEWER_TASK_TEMPLATE
        assert "{code_diff}" in REVIEWER_TASK_TEMPLATE
        assert "{pr_title}" in SECURITY_TASK_TEMPLATE
        assert "{code_diff}" in SECURITY_TASK_TEMPLATE
        assert "{pr_title}" in QA_TASK_TEMPLATE
        assert "{code_diff}" in QA_TASK_TEMPLATE

    def test_task_templates_format_without_error(self):
        """Format task template với dữ liệu thực tế không được raise exception"""
        from core.prompts import (
            REVIEWER_TASK_TEMPLATE,
            SECURITY_TASK_TEMPLATE,
            QA_TASK_TEMPLATE,
        )
        kwargs = {
            "pr_title": "feat: Add user login",
            "author": "dev_test",
            "repo": "org/my-app",
            "code_diff": "+ def login(user, pw): pass"
        }
        # Happy path — format đầy đủ
        result_r = REVIEWER_TASK_TEMPLATE.format(**kwargs)
        assert "feat: Add user login" in result_r

        result_s = SECURITY_TASK_TEMPLATE.format(**kwargs)
        assert "feat: Add user login" in result_s

        result_q = QA_TASK_TEMPLATE.format(**kwargs)
        assert "feat: Add user login" in result_q


# ─────────────────────────────────────────────────────────────────
# Test 2: Score Calculator (core/orchestrator.py)
# ─────────────────────────────────────────────────────────────────
class TestScoreCalculator:
    """Kiểm tra thuật toán tính điểm tổng hợp"""

    def _calculate_overall_score(self, reviewer: dict, security: dict, qa: dict) -> float:
        """Copy logic tính điểm từ Orchestrator (test độc lập)"""
        code_score = reviewer.get("code_quality_score", 50) * 0.30
        security_score = security.get("security_score", 50) * 0.50
        passed = qa.get("tests_passed", 0)
        failed = qa.get("tests_failed", 0)
        total_tests = passed + failed
        qa_score = (passed / total_tests * 100 if total_tests > 0 else 50) * 0.20
        return round(code_score + security_score + qa_score, 1)

    def test_perfect_score(self):
        """Code hoàn hảo: code=100, security=100, tests=all pass → ~100"""
        reviewer = {"code_quality_score": 100}
        security = {"security_score": 100}
        qa = {"tests_passed": 10, "tests_failed": 0}
        score = self._calculate_overall_score(reviewer, security, qa)
        assert score == 100.0

    def test_zero_score_all_fail(self):
        """Code tệ: code=0, security=0, tests=all fail → ~0"""
        reviewer = {"code_quality_score": 0}
        security = {"security_score": 0}
        qa = {"tests_passed": 0, "tests_failed": 10}
        score = self._calculate_overall_score(reviewer, security, qa)
        assert score == 0.0

    def test_weighted_correctly(self):
        """Kiểm tra trọng số: Security 50%, Code 30%, QA 20%"""
        reviewer = {"code_quality_score": 100}
        security = {"security_score": 0}
        qa = {"tests_passed": 0, "tests_failed": 0}
        # Chỉ code tốt: 100*0.3=30, security: 0*0.5=0, qa default 50*0.2=10 → 40
        score = self._calculate_overall_score(reviewer, security, qa)
        assert score == pytest.approx(40.0, abs=1.0)

    def test_partial_test_pass(self):
        """5 pass / 5 fail → qa_score = 50% → qa contribution = 50*0.2=10"""
        reviewer = {"code_quality_score": 0}
        security = {"security_score": 0}
        qa = {"tests_passed": 5, "tests_failed": 5}
        score = self._calculate_overall_score(reviewer, security, qa)
        assert score == pytest.approx(10.0, abs=1.0)

    def test_missing_keys_use_defaults(self):
        """Khi thiếu key, dùng giá trị mặc định 50 (không raise KeyError)"""
        score = self._calculate_overall_score({}, {}, {})
        # code=50*0.3=15, security=50*0.5=25, qa=50*0.2=10 → 50
        assert score == pytest.approx(50.0, abs=1.0)

    def test_score_range(self):
        """Score phải luôn trong khoảng 0–100"""
        import random
        for _ in range(10):
            reviewer = {"code_quality_score": random.randint(0, 100)}
            security = {"security_score": random.randint(0, 100)}
            total = random.randint(0, 20)
            passed = random.randint(0, total)
            qa = {"tests_passed": passed, "tests_failed": total - passed}
            score = self._calculate_overall_score(reviewer, security, qa)
            assert 0 <= score <= 100, f"Score {score} ngoài phạm vi!"



# ─────────────────────────────────────────────────────────────────
# Test 3: Report Generator (core/report_generator.py)
# ─────────────────────────────────────────────────────────────────
class TestReportGenerator:
    """Kiểm tra Report Generator"""

    @pytest.fixture
    def generator(self):
        from core.report_generator import ReportGenerator
        return ReportGenerator()

    @pytest.fixture
    def sample_data(self):
        return {
            "pr_info": {
                "number": 42,
                "title": "feat: Add authentication",
                "author": "dev_user",
                "url": "https://github.com/org/repo/pull/42",
                "repo": "org/repo"
            },
            "reviewer_result": {
                "code_quality_score": 75,
                "summary": "Nhìn chung code ổn, vài chỗ cần cải thiện",
                "issues": [
                    {"title": "Thiếu error handling",
                     "severity": "high", "file_path": "auth.py",
                     "line_number": 10, "description": "...", "suggestion": "..."}
                ],
                "positive_notes": ["Cấu trúc code rõ ràng"]
            },
            "security_result": {
                "security_score": 60,
                "summary": "Tìm thấy SQL Injection",
                "risk_level": "high",
                "issues": [
                    {"title": "SQL Injection",
                     "severity": "critical", "issue_type": "security",
                     "file_path": "db.py", "cwe_id": "CWE-89",
                     "description": "...", "suggestion": "..."}
                ],
                "vulnerabilities": []
            },
            "qa_result": {
                "summary": "Sinh được 5 test cases",
                "test_coverage_estimate": 70,
                "tests_passed": 4,
                "tests_failed": 1,
                "test_results": []
            }
        }

    def test_generate_returns_dict(self, generator, sample_data):
        """generate() phải trả về dict với summary, full_report, recommendation"""
        result = generator.generate(
            pr_info=sample_data["pr_info"],
            reviewer_result=sample_data["reviewer_result"],
            security_result=sample_data["security_result"],
            qa_result=sample_data["qa_result"],
            overall_score=65.0
        )
        assert "summary" in result
        assert "full_report" in result
        assert "recommendation" in result

    def test_critical_issue_triggers_request_changes(self, generator, sample_data):
        """Có issue critical → recommendation phải là REQUEST_CHANGES"""
        result = generator.generate(
            pr_info=sample_data["pr_info"],
            reviewer_result={"issues": [{"severity": "critical"}], "code_quality_score": 50,
                             "summary": "", "positive_notes": []},
            security_result={"security_score": 50, "summary": "", "risk_level": "low",
                             "issues": [], "vulnerabilities": []},
            qa_result={"tests_passed": 5, "tests_failed": 0, "summary": "",
                       "test_coverage_estimate": 80, "test_results": []},
            overall_score=70.0
        )
        assert result["recommendation"] == "REQUEST_CHANGES"

    def test_high_score_approves(self, generator, sample_data):
        """Score >= 70, không có critical → APPROVE"""
        result = generator.generate(
            pr_info=sample_data["pr_info"],
            reviewer_result={"issues": [], "code_quality_score": 90,
                             "summary": "Tuyệt vời", "positive_notes": []},
            security_result={"security_score": 90, "summary": "", "risk_level": "low",
                             "issues": [], "vulnerabilities": []},
            qa_result={"tests_passed": 10, "tests_failed": 0, "summary": "",
                       "test_coverage_estimate": 90, "test_results": []},
            overall_score=90.0
        )
        assert result["recommendation"] == "APPROVE"

    def test_full_report_contains_pr_number(self, generator, sample_data):
        """Báo cáo đầy đủ phải chứa PR number"""
        result = generator.generate(
            pr_info=sample_data["pr_info"],
            reviewer_result=sample_data["reviewer_result"],
            security_result=sample_data["security_result"],
            qa_result=sample_data["qa_result"],
            overall_score=65.0
        )
        assert "#42" in result["full_report"]

    def test_full_report_is_markdown(self, generator, sample_data):
        """Báo cáo đầy đủ phải dạng Markdown (có headers #)"""
        result = generator.generate(
            pr_info=sample_data["pr_info"],
            reviewer_result=sample_data["reviewer_result"],
            security_result=sample_data["security_result"],
            qa_result=sample_data["qa_result"],
            overall_score=65.0
        )
        assert "# " in result["full_report"]
        assert "##" in result["full_report"]


# ─────────────────────────────────────────────────────────────────
# Test 4: QA Agent Language Detection
# ─────────────────────────────────────────────────────────────────
class TestQAAgentLanguageDetection:
    """Kiểm tra logic phát hiện ngôn ngữ của QA Agent"""

    @pytest.fixture
    def qa_agent(self):
        from unittest.mock import MagicMock
        import sys
        genai_mock = MagicMock()
        sys.modules["google.generativeai"] = genai_mock
        import importlib
        import agents.qa_agent as qa_mod
        importlib.reload(qa_mod)
        return qa_mod.QAAgent()

    def test_detect_python(self, qa_agent):
        """Code có .py hoặc 'def ' → phát hiện là python"""
        diff = "+def calculate(a, b):\n+    return a + b"
        assert qa_agent._detect_language(diff) == "python"

    def test_detect_nodejs(self, qa_agent):
        """Code có .js hoặc 'const ' → phát hiện là nodejs"""
        diff = "+const calculate = (a, b) => a + b;"
        assert qa_agent._detect_language(diff) == "nodejs"

    def test_detect_mixed(self, qa_agent):
        """Code có cả Python lẫn JS → phát hiện là mixed"""
        diff = "+def func(): pass\n+const x = 1;"
        assert qa_agent._detect_language(diff) == "mixed"

    def test_default_to_python(self, qa_agent):
        """Code không rõ ngôn ngữ → mặc định python"""
        diff = "+# some comment\n+return value"
        assert qa_agent._detect_language(diff) == "python"


# ─────────────────────────────────────────────────────────────────
# Test 5: Security Agent FAQ Mapping
# ─────────────────────────────────────────────────────────────────
class TestSecurityAgentFAQ:
    """Kiểm tra Security Agent FAQ mapping từ CWE"""

    @pytest.fixture
    def security_agent(self):
        from unittest.mock import MagicMock
        import sys
        genai_mock = MagicMock()
        sys.modules["google.generativeai"] = genai_mock
        import importlib
        import agents.security_agent as sec_mod
        importlib.reload(sec_mod)
        return sec_mod.SecurityAgent()

    def test_get_faq_for_known_cwe(self, security_agent):
        """CWE-89 (SQL Injection) phải trả về FAQ entry"""
        vulns = [{"cwe_id": "CWE-89"}]
        faqs = security_agent.get_faq_entries(vulns)
        assert len(faqs) == 1
        assert faqs[0]["related_cwe"] == "CWE-89"

    def test_no_duplicate_faq(self, security_agent):
        """Cùng CWE xuất hiện 2 lần → chỉ 1 FAQ entry"""
        vulns = [{"cwe_id": "CWE-89"}, {"cwe_id": "CWE-89"}]
        faqs = security_agent.get_faq_entries(vulns)
        assert len(faqs) == 1

    def test_unknown_cwe_returns_empty(self, security_agent):
        """CWE không có trong Knowledge Base → không có FAQ"""
        vulns = [{"cwe_id": "CWE-9999"}]
        faqs = security_agent.get_faq_entries(vulns)
        assert len(faqs) == 0

    def test_multiple_cwes_returns_multiple_faqs(self, security_agent):
        """Nhiều CWE khác nhau → nhiều FAQ entries"""
        vulns = [
            {"cwe_id": "CWE-89"},   # SQL Injection
            {"cwe_id": "CWE-79"},   # XSS
            {"cwe_id": "CWE-352"},  # CSRF
        ]
        faqs = security_agent.get_faq_entries(vulns)
        assert len(faqs) == 3

    def test_empty_vulns_returns_empty_faq(self, security_agent):
        """Không có vulnerability → không có FAQ"""
        faqs = security_agent.get_faq_entries([])
        assert faqs == []
