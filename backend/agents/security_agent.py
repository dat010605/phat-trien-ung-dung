"""
Agent 2: Security Specialist
Quét và phát hiện các lỗ hổng bảo mật trong code (OWASP Top 10 2021)

Tuần 4: Tinh chỉnh kịch bản ngữ cảnh (Prompt Engineering) từ module core/prompts.py
Tuần 5: Nhận reviewer_context từ Agent 1 (Sequential Pipeline)
         → Tránh báo cáo trùng lặp lỗi logic đã phát hiện
         → Tập trung vào lỗ hổng bảo mật riêng biệt
"""
import json
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import google.generativeai as genai
from config import settings
from core.prompts import (
    SECURITY_SYSTEM_PROMPT,
    SECURITY_TASK_TEMPLATE,
    CWE_FAQ_KNOWLEDGE_BASE,
)

genai.configure(api_key=settings.GEMINI_API_KEY, transport="rest")


class SecurityAgent:
    """
    Agent 2: Chuyên gia bảo mật, phát hiện lỗ hổng OWASP Top 10.

    Prompt Engineering (Tuần 4):
    - System prompt chi tiết theo từng OWASP category (A01–A10)
    - Chain-of-thought: phân tích luồng dữ liệu từ input → output
    - Yêu cầu attack scenario cụ thể cho từng lỗ hổng
    - Fix suggestion kèm code mẫu an toàn

    Inter-Agent Communication (Tuần 5):
    - Nhận reviewer_context: tóm tắt kết quả của Agent 1
    - Dùng context đó để làm giàu prompt, tránh trùng lặp
    """

    def __init__(self):
        self.model = genai.GenerativeModel(
            model_name=settings.GEMINI_MODEL,
            system_instruction=SECURITY_SYSTEM_PROMPT,
            generation_config=genai.types.GenerationConfig(
                temperature=0.1,          # Rất thấp = cực kỳ chính xác, ít hallucination
                response_mime_type="application/json",
                max_output_tokens=8192,
            )
        )
        self.agent_name = "security"
        self.conversation_history = []

    def _add_to_history(self, role: str, content: str):
        """Lưu lịch sử hội thoại nội bộ để audit"""
        self.conversation_history.append({"role": role, "content": content})

    def get_faq_entries(self, vulnerabilities: list) -> list:
        """
        Lấy danh sách FAQ entries từ các vulnerability được tìm thấy.
        Dùng CWE_FAQ_KNOWLEDGE_BASE từ module prompts.py
        """
        faq_list = []
        seen_cwes = set()
        for vuln in vulnerabilities:
            cwe = vuln.get("cwe_id", "")
            if cwe in CWE_FAQ_KNOWLEDGE_BASE and cwe not in seen_cwes:
                faq_list.append(CWE_FAQ_KNOWLEDGE_BASE[cwe])
                seen_cwes.add(cwe)
        return faq_list

    async def scan(self, pr_title: str, code_diff: str,
                   author: str = "unknown", repo: str = "",
                   reviewer_context: str = "") -> dict:
        """
        Quét bảo mật code diff theo OWASP Top 10 2021.

        Args:
            pr_title: Tiêu đề Pull Request
            code_diff: Nội dung code diff (git diff format)
            author: Tên tác giả PR
            repo: Tên repository
            reviewer_context: (Tuần 5) Kết quả của Agent 1 để tránh trùng lặp

        Returns:
            dict với vulnerabilities, security_score, faq_entries, conversation
        """
        print(f"\n🛡️  [Security Agent] Đang quét bảo mật PR: '{pr_title}'...")
        if reviewer_context:
            print(f"   📨 Nhận context từ Agent 1 (Tuần 5 - Sequential Pipeline)")
            print(f"   📋 OWASP Top 10 2021 + Inter-Agent Communication")
        else:
            print(f"   📋 Sử dụng kịch bản ngữ cảnh OWASP Top 10 2021")

        # Nếu có reviewer_context, thêm vào đầu prompt để Agent 2 biết
        context_block = ""
        if reviewer_context:
            context_block = f"""
## THÔNG TIN TỪ AGENT 1 (CODE REVIEWER) - ĐỌC TRƯỚC KHI PHÂN TÍCH
{reviewer_context}

## LƯU Ý QUAN TRỌNG
Agent 1 đã phát hiện các lỗi logic ở trên. Bạn là Agent 2 chuyên về BẢO MẬT.
Hãy tập trung vào LỖ HỔNG BẢO MẬT (SQL Injection, XSS, CSRF, v.v.)
KHÔNG báo cáo lại các lỗi logic mà Agent 1 đã phát hiện.
"""

        full_diff = code_diff[:10000]
        task_prompt = context_block + SECURITY_TASK_TEMPLATE.format(
            pr_title=pr_title,
            repo=repo or "N/A",
            code_diff=full_diff
        )

        self._add_to_history("user", task_prompt)

        try:
            response = self.model.generate_content(task_prompt)
            raw_response = response.text
            self._add_to_history("assistant", raw_response)

            result = json.loads(raw_response)
            result["agent"] = self.agent_name
            result["conversation"] = self.conversation_history.copy()

            # Chuyển vulnerabilities thành format issues (tương thích với orchestrator)
            issues = []
            for vuln in result.get("vulnerabilities", []):
                issues.append({
                    "title": vuln.get("title", ""),
                    "description": vuln.get("description", ""),
                    "severity": vuln.get("severity", "medium"),
                    "cwe_id": vuln.get("cwe_id"),
                    "file_path": vuln.get("file_path", ""),
                    "line_number": vuln.get("line_number"),
                    "code_snippet": vuln.get("code_snippet"),
                    "suggestion": vuln.get("suggestion", ""),
                    "issue_type": "security"
                })
            result["issues"] = issues

            # Lấy FAQ entries từ Knowledge Base (prompts.py)
            result["faq_entries"] = self.get_faq_entries(result.get("vulnerabilities", []))

            vuln_count = len(result.get("vulnerabilities", []))
            score = result.get("security_score", 0)
            risk = result.get("risk_level", "unknown").upper()

            print(f"✅ [Security Agent] Tìm thấy {vuln_count} lỗ hổng")
            print(f"   🔒 Security Score: {score}/100")
            print(f"   ⚠️  Risk Level: {risk}")

            return result

        except json.JSONDecodeError as e:
            print(f"❌ [Security Agent] Lỗi parse JSON: {e}")
            return self._error_response(str(e))
        except Exception as e:
            print(f"❌ [Security Agent] Lỗi: {e}")
            return self._error_response(str(e))

    def _error_response(self, error_msg: str) -> dict:
        """Trả về response mặc định khi có lỗi"""
        return {
            "agent": self.agent_name,
            "summary": f"Không thể phân tích bảo mật: {error_msg}",
            "security_score": 0,
            "risk_level": "unknown",
            "vulnerabilities": [],
            "issues": [],
            "faq_entries": [],
            "error": error_msg,
            "conversation": self.conversation_history.copy()
        }
