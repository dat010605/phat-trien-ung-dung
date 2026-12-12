"""
Agent 3: QA Agent
Tự động sinh Unit Test và chạy trong sandbox an toàn.

Tuần 4: Phát triển kịch bản ngữ cảnh cho QA Agent
  - Hỗ trợ Python (pytest) và NodeJS (Jest)
  - AAA Pattern (Arrange-Act-Assert)
  - Edge case + error case coverage
"""
import json
import subprocess
import tempfile
import os
import sys
import time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import google.generativeai as genai
from config import settings
from core.prompts import QA_SYSTEM_PROMPT, QA_TASK_TEMPLATE

genai.configure(api_key=settings.GEMINI_API_KEY, transport="rest")


class QAAgent:
    """
    Agent 3: Sinh và chạy Unit Test tự động.

    Prompt Engineering (Tuần 4):
    - System prompt chi tiết: AAA Pattern, 3 loại test case (happy/edge/error)
    - Hỗ trợ Python pytest + NodeJS Jest
    - Mock/patch dependencies ngoại vi
    - Naming convention rõ ràng
    """

    def __init__(self):
        self.model = genai.GenerativeModel(
            model_name=settings.GEMINI_MODEL,
            system_instruction=QA_SYSTEM_PROMPT,
            generation_config=genai.types.GenerationConfig(
                temperature=0.3,
                response_mime_type="application/json",
                max_output_tokens=8192,
            )
        )
        self.agent_name = "qa"
        self.conversation_history = []

    def _add_to_history(self, role: str, content: str):
        self.conversation_history.append({"role": role, "content": content})

    def _detect_language(self, code_diff: str) -> str:
        """
        Phát hiện ngôn ngữ chính trong code diff.
        Returns: 'python' | 'nodejs' | 'mixed'
        """
        has_python = any(ext in code_diff for ext in [".py", "def ", "import ", "pytest"])
        has_js = any(ext in code_diff for ext in [".js", ".ts", "const ", "require(", "import {"])

        if has_python and has_js:
            return "mixed"
        elif has_js:
            return "nodejs"
        return "python"

    def _run_python_test(self, test_code: str, timeout: int = 30) -> dict:
        """
        Chạy Python test code trong sandbox an toàn (temporary directory).
        Returns: { status, output, error, execution_time }
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = os.path.join(tmpdir, "test_generated.py")
            with open(test_file, "w", encoding="utf-8") as f:
                f.write(test_code)

            start_time = time.time()
            try:
                result = subprocess.run(
                    [sys.executable, "-m", "pytest", test_file,
                     "-v", "--tb=short", "--no-header", "-q",
                     "--timeout=10"],           # Timeout từng test
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=tmpdir
                )
                execution_time = time.time() - start_time
                output = result.stdout + result.stderr

                if result.returncode == 0:
                    status = "passed"
                elif result.returncode == 1:
                    status = "failed"
                else:
                    status = "error"

                return {
                    "status": status,
                    "output": output[:3000],
                    "error": result.stderr[:500] if result.returncode != 0 else None,
                    "execution_time": round(execution_time, 2),
                    "language": "python"
                }

            except subprocess.TimeoutExpired:
                return {
                    "status": "error",
                    "output": "",
                    "error": f"Test timeout sau {timeout} giây",
                    "execution_time": timeout,
                    "language": "python"
                }
            except Exception as e:
                return {
                    "status": "error",
                    "output": "",
                    "error": str(e),
                    "execution_time": 0.0,
                    "language": "python"
                }

    def _run_nodejs_test(self, test_code: str, timeout: int = 30) -> dict:
        """
        Chạy NodeJS Jest test trong sandbox an toàn.
        Returns: { status, output, error, execution_time }
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = os.path.join(tmpdir, "test_generated.test.js")
            with open(test_file, "w", encoding="utf-8") as f:
                f.write(test_code)

            # Kiểm tra npx có sẵn không
            try:
                subprocess.run(["npx", "--version"], capture_output=True, timeout=5)
            except (subprocess.TimeoutExpired, FileNotFoundError):
                return {
                    "status": "skipped",
                    "output": "Node.js/npx chưa được cài đặt trên hệ thống",
                    "error": "NodeJS not available",
                    "execution_time": 0.0,
                    "language": "nodejs"
                }

            start_time = time.time()
            try:
                result = subprocess.run(
                    ["npx", "--yes", "jest", test_file,
                     "--no-coverage", "--verbose", "--forceExit"],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=tmpdir
                )
                execution_time = time.time() - start_time
                output = result.stdout + result.stderr

                status = "passed" if result.returncode == 0 else "failed"

                return {
                    "status": status,
                    "output": output[:3000],
                    "error": result.stderr[:500] if result.returncode != 0 else None,
                    "execution_time": round(execution_time, 2),
                    "language": "nodejs"
                }

            except subprocess.TimeoutExpired:
                return {
                    "status": "error",
                    "output": "",
                    "error": f"Test timeout sau {timeout} giây",
                    "execution_time": timeout,
                    "language": "nodejs"
                }
            except Exception as e:
                return {
                    "status": "error",
                    "output": "",
                    "error": str(e),
                    "execution_time": 0.0,
                    "language": "nodejs"
                }

    def _run_test_in_sandbox(self, test_code: str, language: str = "python",
                              timeout: int = 30) -> dict:
        """Dispatch test runner theo ngôn ngữ"""
        if language == "nodejs":
            return self._run_nodejs_test(test_code, timeout)
        return self._run_python_test(test_code, timeout)

    async def generate_and_run(self, pr_title: str, code_diff: str,
                                repo: str = "") -> dict:
        """
        Sinh Unit Test từ code diff và chạy trong sandbox.

        Args:
            pr_title: Tiêu đề Pull Request
            code_diff: Nội dung code diff
            repo: Tên repository

        Returns:
            dict với test_results, coverage_estimate, conversation
        """
        detected_lang = self._detect_language(code_diff)
        print(f"\n🧪 [QA Agent] Đang sinh Unit Test cho PR: '{pr_title}'...")
        print(f"   📋 Kịch bản ngữ cảnh: Python/NodeJS AAA Pattern (Tuần 4)")
        print(f"   🔎 Ngôn ngữ phát hiện: {detected_lang}")

        task_prompt = QA_TASK_TEMPLATE.format(
            pr_title=pr_title,
            repo=repo or "N/A",
            code_diff=code_diff[:8000]
        )

        self._add_to_history("user", task_prompt)

        try:
            response = self.model.generate_content(task_prompt)
            raw_response = response.text
            self._add_to_history("assistant", raw_response)

            ai_result = json.loads(raw_response)
            framework = ai_result.get("test_framework", "pytest")

            # Chạy từng test suite
            all_test_results = []
            total_passed = 0
            total_failed = 0

            for suite in ai_result.get("test_suites", []):
                test_code = suite.get("test_code", "")
                suite_name = suite.get("name", "Unknown")

                # Xác định ngôn ngữ của suite
                lang = "nodejs" if framework in ("jest", "mocha") else "python"

                print(f"   ▶ Chạy {suite_name} [{lang}]...")
                run_result = self._run_test_in_sandbox(test_code, lang)

                if run_result["status"] == "passed":
                    total_passed += len(suite.get("test_cases", []))
                elif run_result["status"] in ("failed", "error"):
                    total_failed += len(suite.get("test_cases", []))

                status_icon = {"passed": "✅", "failed": "❌", "error": "💥", "skipped": "⏭️"}.get(
                    run_result["status"], "❓"
                )
                print(f"   {status_icon} {suite_name}: {run_result['status']} ({run_result['execution_time']}s)")

                # Ghi kết quả từng test case
                for test_case in suite.get("test_cases", []):
                    all_test_results.append({
                        "test_name": f"{suite_name}::{test_case['name']}",
                        "test_code": test_code,
                        "language": lang,
                        "status": run_result["status"],
                        "output": run_result["output"],
                        "error_message": run_result.get("error"),
                        "execution_time": run_result["execution_time"]
                    })

            result = {
                "agent": self.agent_name,
                "summary": ai_result.get("summary", ""),
                "test_framework": framework,
                "test_coverage_estimate": ai_result.get("test_coverage_estimate", 0),
                "test_results": all_test_results,
                "tests_passed": total_passed,
                "tests_failed": total_failed,
                "notes": ai_result.get("notes", ""),
                "conversation": self.conversation_history.copy()
            }

            print(f"✅ [QA Agent] {total_passed} passed, {total_failed} failed | "
                  f"Coverage ước tính: {ai_result.get('test_coverage_estimate', 0)}%")
            return result

        except json.JSONDecodeError as e:
            print(f"❌ [QA Agent] Lỗi parse JSON: {e}")
            return self._error_response(str(e))
        except Exception as e:
            print(f"❌ [QA Agent] Lỗi: {e}")
            return self._error_response(str(e))

    def _error_response(self, error_msg: str) -> dict:
        """Trả về response mặc định khi có lỗi"""
        return {
            "agent": self.agent_name,
            "summary": f"Không thể sinh test: {error_msg}",
            "test_framework": "unknown",
            "test_coverage_estimate": 0,
            "test_results": [],
            "tests_passed": 0,
            "tests_failed": 0,
            "error": error_msg,
            "conversation": self.conversation_history.copy()
        }
