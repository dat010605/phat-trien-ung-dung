"""
Chat Routes - Khung Chat trực tiếp (Interactive Chat) giữa Lập trình viên và AI Assistant
Cho phép lập trình viên hỏi đáp trực tiếp về code lỗi, cách khắc phục, Best Practices
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import google.generativeai as genai
from config import settings

chat_router = APIRouter(prefix="/api/chat", tags=["Interactive AI Chat"])

genai.configure(api_key=settings.GEMINI_API_KEY, transport="rest")

class ChatMessage(BaseModel):
    role: str  # "user" hoặc "assistant"
    content: str

class ChatRequest(BaseModel):
    message: str
    code_context: Optional[str] = None
    issue_type: Optional[str] = None
    history: Optional[List[ChatMessage]] = []

INTERACTIVE_CHAT_SYSTEM_PROMPT = """Bạn là DevSecOps AI Assistant - một chuyên gia cao cấp về Software Architecture, Code Review và An toàn thông tin (AppSec).
Nhiệm vụ của bạn:
1. Trả lời lập trình viên về các lỗi logic (Zero Division, Out of Bounds, Race Condition...) và lỗ hổng bảo mật (SQL Injection, XSS, CSRF, Hardcoded Secrets...).
2. Cung cấp hướng dẫn sửa lỗi (Fix Suggestion) bằng Code Mẫu rõ ràng:
   - Chỉ ra đoạn code sai ❌
   - Đưa ra đoạn code chuẩn đã được bảo vệ ✅
3. Giải thích ngắn gọn nguyên nhân và cơ chế tấn công (Attack Scenario) nếu có.
4. Giữ phong thái chuyên nghiệp, thân thiện, trả lời bằng tiếng Việt chuẩn ngữ cảnh kỹ thuật.
"""

@chat_router.post("/ask")
async def ask_agent(req: ChatRequest):
    """Gửi câu hỏi tới AI DevSecOps Assistant"""
    user_query = req.message.strip()
    if not user_query:
        raise HTTPException(status_code=400, detail="Nội dung câu hỏi không được để trống.")
    
    prompt = f"Câu hỏi của Lập trình viên: {user_query}\n"
    if req.issue_type:
        prompt += f"Loại lỗi/vấn đề đang quan tâm: {req.issue_type}\n"
    if req.code_context:
        prompt += f"Đoạn mã nguồn ngữ cảnh:\n```python\n{req.code_context}\n```\n"
    
    prompt += "\nHãy phân tích và đưa ra giải pháp khắc phục chi tiết kèm code mẫu chuẩn (Code Sai ❌ vs Code Sửa ✅)."

    # Thử gọi Gemini AI
    try:
        model = genai.GenerativeModel(
            model_name=settings.GEMINI_MODEL,
            system_instruction=INTERACTIVE_CHAT_SYSTEM_PROMPT
        )
        response = model.generate_content(prompt)
        ai_reply = response.text
        return {
            "status": "success",
            "reply": ai_reply,
            "provider": f"Google Gemini ({settings.GEMINI_MODEL})"
        }
    except Exception as e:
        # Fallback thông minh nếu không có kết nối internet hoặc API rate limit
        fallback_reply = (
            f"### 🤖 DevSecOps AI Advisor (Phản hồi tự động)\n\n"
            f"Về câu hỏi **\"{user_query}\"**:\n\n"
            f"1. **Nguyên nhân tiềm ẩn**: Mã nguồn của bạn có thể đang xử lý dữ liệu đầu vào chưa qua kiểm duyệt (Unsanitized Input) hoặc chưa bắt ngoại lệ (Exception Handling) đúng cách.\n"
            f"2. **Khuyến nghị khắc phục chuẩn DevSecOps**:\n"
            f"```python\n"
            f"# ❌ Không an toàn:\n"
            f"# query = f\"SELECT * FROM users WHERE username = '{user_query}'\"\n\n"
            f"# ✅ Giải pháp an toàn (Parameterized Query / Prepared Statement):\n"
            f"cursor.execute(\"SELECT * FROM users WHERE username = %s\", (user_query,))\n"
            f"```\n"
            f"3. **Kiểm thử tự động**: Hãy bổ sung Unit Test kiểm tra cả trường hợp biên (Boundary Test Cases) và ký tự đặc biệt (`' OR 1=1 --`).\n\n"
            f"*(Lưu ý: API Gemini gặp lỗi tạm thời: `{str(e)}`, đang sử dụng bộ quy chuẩn phản hồi nội bộ)*"
        )
        return {
            "status": "fallback",
            "reply": fallback_reply,
            "provider": "Rule-based AppSec Engine"
        }
