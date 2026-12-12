"""
Agent 1: Code Reviewer
Phân tích code diff và phát hiện các lỗi logic, code smell, vi phạm best practice.

Tuần 4: Cập nhật sử dụng kịch bản ngữ cảnh từ module core/prompts.py
"""
import json
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import google.generativeai as genai
from config import settings
from core.prompts import REVIEWER_SYSTEM_PROMPT, REVIEWER_TASK_TEMPLATE

genai.configure(api_key=settings.GEMINI_API_KEY, transport="rest")


class ReviewerAgent:
    """
    Agent 1: Chuyên phân tích lỗi logic và chất lượng code.

    Prompt Engineering (Tuần 4):
    - System prompt phân loại 4 nhóm: Logic Error, Code Smell,
      Best Practice, Performance
    - Yêu cầu code snippet + fix suggestion cụ thể cho mỗi issue
    """

    def __init__(self):
        self.model = genai.GenerativeModel(
            model_name=settings.GEMINI_MODEL,
            system_instruction=REVIEWER_SYSTEM_PROMPT,
            generation_config=genai.types.GenerationConfig(
                temperature=0.2,           # Thấp = chính xác, ít sáng tạo
                response_mime_type="application/json",
                max_output_tokens=8192,
            )
        )
        self.agent_name = "reviewer"
        self.conversation_history = []

    def _add_to_history(self, role: str, content: str):
        """Lưu lịch sử hội thoại nội bộ để audit"""
        self.conversation_history.append({"role": role, "content": content})

    async def analyze(self, pr_title: str, author: str, code_diff: str,
                      repo: str = "") -> dict:
        """
        Phân tích code diff và trả về danh sách issues.

        Args:
            pr_title: Tiêu đề Pull Request
            author: Tên tác giả
            code_diff: Nội dung code diff (git diff format)
            repo: Tên repository

        Returns:
            dict: { summary, code_quality_score, issues, positive_notes, conversation }
        """
        print(f"\n🔍 [Reviewer Agent] Đang phân tích PR: '{pr_title}'...")
        print(f"   📋 Kịch bản ngữ cảnh: Logic/Smell/BestPractice/Performance (Tuần 4)")

        task_prompt = REVIEWER_TASK_TEMPLATE.format(
            pr_title=pr_title,
            author=author,
            repo=repo or "N/A",
            code_diff=code_diff[:10000]    # Tăng từ 8000 → 10000 ký tự
        )

        self._add_to_history("user", task_prompt)

        try:
            response = self.model.generate_content(task_prompt)
            raw_response = response.text
            self._add_to_history("assistant", raw_response)

            result = json.loads(raw_response)
            result["agent"] = self.agent_name
            result["conversation"] = self.conversation_history.copy()

            # Đánh dấu loại issue
            for issue in result.get("issues", []):
                issue["issue_type"] = "logic"

            issue_count = len(result.get("issues", []))
            score = result.get("code_quality_score", 0)
            print(f"✅ [Reviewer Agent] Tìm thấy {issue_count} vấn đề")
            print(f"   📊 Code Quality Score: {score}/100")

            return result

        except json.JSONDecodeError as e:
            print(f"❌ [Reviewer Agent] Lỗi parse JSON: {e}")
            return self._error_response(str(e))
        except Exception as e:
            print(f"❌ [Reviewer Agent] Lỗi API: {e}")
            return self._error_response(str(e))

    async def follow_up(self, question: str) -> str:
        """
        Hỏi thêm agent về một issue cụ thể (multi-turn conversation).
        Dùng lịch sử hội thoại đã lưu để cung cấp context.
        """
        self._add_to_history("user", question)
        chat = self.model.start_chat(history=[
            {"role": msg["role"], "parts": [msg["content"]]}
            for msg in self.conversation_history[:-1]
        ])
        response = chat.send_message(question)
        self._add_to_history("assistant", response.text)
        return response.text

    def _error_response(self, error_msg: str) -> dict:
        """Trả về response mặc định khi có lỗi"""
        return {
            "agent": self.agent_name,
            "summary": f"Không thể phân tích code: {error_msg}",
            "code_quality_score": 0,
            "issues": [],
            "positive_notes": [],
            "error": error_msg,
            "conversation": self.conversation_history.copy()
        }
