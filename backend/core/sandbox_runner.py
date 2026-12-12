"""
Sandbox Runner - Module thực thi cô lập Unit Tests (Tuần 8)
────────────────────────────────────────────────────────────
Tự động chạy các file Unit Test (pytest / jest) do Agent 3 sinh ra
trong môi trường subprocess cô lập với:
  - Timeout nghiêm ngặt (configurable)
  - Thu thập kết quả Pass/Fail + stack trace đầy đủ
  - Parse output thành structured data
  - Ghi log chi tiết từng bước qua Week8Logger
"""
import os
import re
import sys
import time
import json
import tempfile
import subprocess
from dataclasses import dataclass, field, asdict
from typing import Optional
from pathlib import Path

# ── Thêm đường dẫn backend vào sys.path ──
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.logger import logger


# ─────────────────────────────────────────────────────────────
#  Data Structures
# ─────────────────────────────────────────────────────────────
@dataclass
class TestCaseResult:
    """Kết quả của một test case đơn lẻ."""
    test_id: str
    test_name: str
    status: str          # "passed" | "failed" | "error" | "skipped"
    duration: float = 0.0
    stack_trace: Optional[str] = None
    error_message: Optional[str] = None


@dataclass
class SandboxResult:
    """Kết quả đầy đủ của một lần chạy sandbox."""
    suite_name: str
    language: str            # "python" | "nodejs"
    framework: str           # "pytest" | "jest"
    overall_status: str      # "passed" | "failed" | "error" | "timeout" | "skipped"
    total_tests: int = 0
    passed: int = 0
    failed: int = 0
    errors: int = 0
    skipped: int = 0
    execution_time: float = 0.0
    raw_output: str = ""
    test_cases: list = field(default_factory=list)
    error_message: Optional[str] = None
    test_file_path: Optional[str] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["test_cases"] = [asdict(tc) if isinstance(tc, TestCaseResult) else tc
                           for tc in self.test_cases]
        return d


# ─────────────────────────────────────────────────────────────
#  Parsers
# ─────────────────────────────────────────────────────────────
class PytestOutputParser:
    """Parse output của pytest thành TestCaseResult list."""

    # PASSED app/test.py::test_foo  0.01s
    RESULT_RE = re.compile(
        r"(PASSED|FAILED|ERROR|SKIPPED)\s+([\w/\\.:-]+)\s*(?:\d+\.\d+s)?"
    )
    # FAILED test_foo - AssertionError: ...
    SHORT_FAIL_RE = re.compile(r"FAILED\s+([\w:]+)\s+-\s+(.*)")
    # ===  5 passed, 2 failed in 1.23s ===
    SUMMARY_RE = re.compile(
        r"(\d+) passed|(\d+) failed|(\d+) error|(\d+) warning|(\d+) skipped"
    )

    def parse(self, output: str) -> list[TestCaseResult]:
        results: list[TestCaseResult] = []
        lines = output.splitlines()
        in_traceback = False
        current_fail_name = ""
        traceback_lines: list[str] = []

        for line in lines:
            # Phát hiện bắt đầu traceback block
            if line.startswith("FAILED") and " - " in line:
                m = self.SHORT_FAIL_RE.match(line)
                if m:
                    current_fail_name = m.group(1)
                    traceback_lines = [m.group(2)]
                    in_traceback = False
                continue

            # Phát hiện kết quả pass/fail trực tiếp (verbose mode)
            m = self.RESULT_RE.match(line.strip())
            if m:
                status_map = {
                    "PASSED": "passed", "FAILED": "failed",
                    "ERROR": "error",   "SKIPPED": "skipped"
                }
                test_id = m.group(2).strip()
                results.append(TestCaseResult(
                    test_id=test_id,
                    test_name=test_id.split("::")[-1] if "::" in test_id else test_id,
                    status=status_map.get(m.group(1), "error"),
                ))

        # Nếu không có kết quả từ verbose, thử parse summary
        if not results:
            for line in lines:
                short = re.match(
                    r"\s*([\w_]+)\s+(PASSED|FAILED|ERROR|SKIPPED)", line
                )
                if short:
                    status_map = {
                        "PASSED": "passed", "FAILED": "failed",
                        "ERROR": "error",   "SKIPPED": "skipped"
                    }
                    results.append(TestCaseResult(
                        test_id=short.group(1),
                        test_name=short.group(1),
                        status=status_map.get(short.group(2), "error"),
                    ))

        return results

    def parse_summary(self, output: str) -> dict:
        passed = failed = errors = skipped = 0
        for m in self.SUMMARY_RE.finditer(output):
            if m.group(1): passed  += int(m.group(1))
            if m.group(2): failed  += int(m.group(2))
            if m.group(3): errors  += int(m.group(3))
            if m.group(5): skipped += int(m.group(5))
        return {"passed": passed, "failed": failed,
                "errors": errors, "skipped": skipped}


class JestOutputParser:
    """Parse output của jest thành TestCaseResult list."""

    PASS_TEST_RE  = re.compile(r"✓|✔|√|PASS\s+(.+)")
    FAIL_TEST_RE  = re.compile(r"✕|✗|×|FAIL\s+(.+)")
    # ✓ should return correct value (5ms)
    CASE_RE = re.compile(r"^\s+([✓✔√✕✗×])\s+(.+?)(?:\s+\(\d+\s*ms\))?$")
    SUMMARY_RE = re.compile(
        r"Tests:\s+(?:(\d+) failed,\s*)?(?:(\d+) skipped,\s*)?(\d+) passed"
    )

    def parse(self, output: str) -> list[TestCaseResult]:
        results: list[TestCaseResult] = []
        for line in output.splitlines():
            m = self.CASE_RE.match(line)
            if m:
                icon, name = m.group(1), m.group(2).strip()
                status = "passed" if icon in "✓✔√" else "failed"
                results.append(TestCaseResult(
                    test_id=name,
                    test_name=name,
                    status=status,
                ))
        return results

    def parse_summary(self, output: str) -> dict:
        m = self.SUMMARY_RE.search(output)
        if m:
            failed  = int(m.group(1) or 0)
            skipped = int(m.group(2) or 0)
            passed  = int(m.group(3) or 0)
            return {"passed": passed, "failed": failed,
                    "errors": 0, "skipped": skipped}
        return {"passed": 0, "failed": 0, "errors": 0, "skipped": 0}


# ─────────────────────────────────────────────────────────────
#  SandboxRunner
# ─────────────────────────────────────────────────────────────
class SandboxRunner:
    """
    Chạy Unit Test trong môi trường subprocess cô lập.

    Hỗ trợ:
      - Python / pytest
      - NodeJS / Jest
    Giới hạn:
      - timeout per-suite: mặc định 60s
      - Không có network access (chạy cục bộ)
      - Không chia sẻ state giữa các suite
    """

    DEFAULT_TIMEOUT = 60   # giây

    def __init__(self, timeout: int = DEFAULT_TIMEOUT):
        self.timeout = timeout
        self.pytest_parser = PytestOutputParser()
        self.jest_parser   = JestOutputParser()
        logger.sandbox(f"SandboxRunner khởi tạo | timeout={timeout}s")

    # ── Public API ──────────────────────────────────────────

    def run_suite(self, suite: dict, framework: str = "pytest") -> SandboxResult:
        """
        Chạy một test suite.

        Args:
            suite: dict chứa { name, test_code, ... }
            framework: "pytest" | "jest"

        Returns:
            SandboxResult với kết quả đầy đủ
        """
        name = suite.get("name", "UnknownSuite")
        test_code = suite.get("test_code", "")

        logger.sandbox(f"▶  Bắt đầu chạy suite: '{name}' [{framework}]")

        if not test_code.strip():
            logger.warning(f"Suite '{name}' không có test code, bỏ qua.")
            return SandboxResult(
                suite_name=name, language="python",
                framework=framework, overall_status="skipped",
                error_message="Không có test code"
            )

        if framework in ("jest", "mocha"):
            return self._run_nodejs(name, test_code, framework)
        else:
            return self._run_python(name, test_code, framework)

    def run_all_suites(self, qa_result: dict) -> list[SandboxResult]:
        """
        Chạy tất cả test suite từ kết quả của QA Agent.

        Args:
            qa_result: Output dict từ QAAgent.generate_and_run()

        Returns:
            Danh sách SandboxResult cho mỗi suite
        """
        framework = qa_result.get("test_framework", "pytest")
        suites    = qa_result.get("test_suites_raw", []) or []

        # Nếu không có raw suites, reconstruct từ test_results
        if not suites and qa_result.get("test_results"):
            suites = self._reconstruct_suites(qa_result)

        if not suites:
            logger.warning("Không tìm thấy test suite nào trong QA result.")
            return []

        logger.sandbox(f"📦 Tổng cộng {len(suites)} suite cần chạy | Framework: {framework}")
        all_results: list[SandboxResult] = []

        for i, suite in enumerate(suites, 1):
            logger.sandbox(f"  [{i}/{len(suites)}] Chuẩn bị suite: {suite.get('name', '?')}")
            result = self.run_suite(suite, framework)
            all_results.append(result)
            self._log_suite_result(result)

        # Tổng kết
        total_pass = sum(r.passed for r in all_results)
        total_fail = sum(r.failed + r.errors for r in all_results)
        logger.sandbox(
            f"📊 Sandbox tổng kết: {total_pass} passed | {total_fail} failed | "
            f"{len(all_results)} suites"
        )
        return all_results

    # ── Private: Python runner ───────────────────────────────

    def _run_python(self, name: str, test_code: str, framework: str = "pytest") -> SandboxResult:
        with tempfile.TemporaryDirectory(prefix="sandbox_py_") as tmpdir:
            test_file = os.path.join(tmpdir, "test_sandbox.py")
            with open(test_file, "w", encoding="utf-8") as f:
                f.write(test_code)

            logger.sandbox(f"   📁 Tạo temp file: {test_file}")

            cmd = [
                sys.executable, "-m", "pytest",
                test_file,
                "-v",               # verbose → kết quả từng test
                "--tb=short",       # stack trace ngắn gọn
                "--no-header",
                "-q",
                "--timeout=15",     # per-test timeout (cần pytest-timeout)
            ]

            return self._execute(
                cmd=cmd,
                cwd=tmpdir,
                suite_name=name,
                language="python",
                framework=framework,
                test_file=test_file,
                parser=self.pytest_parser,
            )

    # ── Private: NodeJS runner ───────────────────────────────

    def _run_nodejs(self, name: str, test_code: str, framework: str = "jest") -> SandboxResult:
        # Kiểm tra npx
        try:
            subprocess.run(["npx", "--version"],
                           capture_output=True, timeout=5, check=False)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            logger.warning("Node.js/npx chưa được cài đặt, bỏ qua NodeJS suite.")
            return SandboxResult(
                suite_name=name, language="nodejs", framework=framework,
                overall_status="skipped",
                error_message="Node.js/npx chưa được cài đặt"
            )

        with tempfile.TemporaryDirectory(prefix="sandbox_js_") as tmpdir:
            test_file = os.path.join(tmpdir, "test_sandbox.test.js")
            with open(test_file, "w", encoding="utf-8") as f:
                f.write(test_code)

            pkg = {"jest": {"testEnvironment": "node"}}
            with open(os.path.join(tmpdir, "package.json"), "w") as f:
                json.dump(pkg, f)

            logger.sandbox(f"   📁 Tạo temp file: {test_file}")

            cmd = [
                "npx", "--yes", "jest",
                test_file,
                "--no-coverage",
                "--verbose",
                "--forceExit",
            ]

            return self._execute(
                cmd=cmd,
                cwd=tmpdir,
                suite_name=name,
                language="nodejs",
                framework=framework,
                test_file=test_file,
                parser=self.jest_parser,
            )

    # ── Private: executor ────────────────────────────────────

    @staticmethod
    def _clean_env() -> dict:
        """Chỉ chuyển biến cần để chạy; tuyệt đối không đưa API key/secret vào code do AI sinh."""
        keep = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "HOME", "USERPROFILE", "LANG", "NODE_PATH")
        env = {k: v for k, v in os.environ.items() if k.upper() in keep}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return env

    def _execute(self, cmd: list, cwd: str, suite_name: str,
                 language: str, framework: str, test_file: str,
                 parser) -> SandboxResult:
        """Thực thi lệnh và thu thập kết quả."""
        start = time.time()
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                cwd=cwd,
                env=self._clean_env(),
            )
            elapsed = round(time.time() - start, 2)
            raw_out = (proc.stdout or "") + (proc.stderr or "")

            # Parse test cases
            test_cases = parser.parse(raw_out)
            summary    = parser.parse_summary(raw_out)

            if not test_cases:
                # Fallback: không parse được → dùng returncode
                if proc.returncode == 0:
                    summary["passed"] = max(summary["passed"], 1)
                else:
                    summary["failed"] = max(summary["failed"], 1)

            overall = "passed" if proc.returncode == 0 else "failed"
            if proc.returncode not in (0, 1):
                overall = "error"

            logger.sandbox(
                f"   ⏱  Thời gian: {elapsed}s | Return code: {proc.returncode}"
            )
            if proc.returncode != 0 and proc.stderr:
                logger.error(f"   STDERR: {proc.stderr[:300]}")

            return SandboxResult(
                suite_name=suite_name,
                language=language,
                framework=framework,
                overall_status=overall,
                total_tests=len(test_cases) or (summary["passed"] + summary["failed"] + summary["errors"] + summary["skipped"]),
                passed=summary["passed"],
                failed=summary["failed"],
                errors=summary["errors"],
                skipped=summary["skipped"],
                execution_time=elapsed,
                raw_output=raw_out[:5000],
                test_cases=test_cases,
                test_file_path=test_file,
            )

        except subprocess.TimeoutExpired:
            elapsed = round(time.time() - start, 2)
            logger.error(f"   ⏰ TIMEOUT sau {elapsed}s cho suite '{suite_name}'")
            return SandboxResult(
                suite_name=suite_name, language=language,
                framework=framework, overall_status="timeout",
                execution_time=elapsed,
                error_message=f"Timeout sau {self.timeout}s"
            )

        except FileNotFoundError as e:
            logger.error(f"   🔍 Không tìm thấy lệnh: {e}")
            return SandboxResult(
                suite_name=suite_name, language=language,
                framework=framework, overall_status="error",
                error_message=str(e)
            )

        except Exception as e:
            logger.error(f"   💥 Lỗi không mong đợi: {e}")
            return SandboxResult(
                suite_name=suite_name, language=language,
                framework=framework, overall_status="error",
                error_message=str(e)
            )

    # ── Private: helpers ─────────────────────────────────────

    def _log_suite_result(self, r: SandboxResult):
        icon_map = {
            "passed": "✅", "failed": "❌", "error": "💥",
            "timeout": "⏰", "skipped": "⏭️"
        }
        icon = icon_map.get(r.overall_status, "❓")
        logger.sandbox(
            f"   {icon} [{r.overall_status.upper()}] '{r.suite_name}' | "
            f"{r.passed}✅ {r.failed}❌ {r.errors}💥 | {r.execution_time}s"
        )
        if r.failed > 0 or r.errors > 0:
            for tc in r.test_cases:
                if isinstance(tc, TestCaseResult) and tc.status in ("failed", "error"):
                    logger.error(f"      ↳ FAIL: {tc.test_name}")
                    if tc.error_message:
                        logger.error(f"        {tc.error_message[:200]}")

    def _reconstruct_suites(self, qa_result: dict) -> list:
        """Tạo lại suite list từ test_results nếu không có raw suites."""
        seen_codes: dict[str, list] = {}
        for tr in qa_result.get("test_results", []):
            code = tr.get("test_code", "")
            if code not in seen_codes:
                seen_codes[code] = []
            seen_codes[code].append(tr)

        suites = []
        for code, tests in seen_codes.items():
            name = tests[0].get("test_name", "unknown").split("::")[0]
            suites.append({"name": name, "test_code": code})
        return suites
