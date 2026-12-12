# -*- coding: utf-8 -*-
"""
verify_ai.py — Script kiểm tra kết nối Google Gemini AI cho hệ thống
===================================================================
Chạy script này để xác nhận API Key và kết nối AI thật:
    python verify_ai.py
"""
import sys
import os

# Cấu hình UTF-8 cho Windows
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT_DIR, "backend"))

from config import settings
import google.generativeai as genai

print("=" * 65)
print("     KIỂM TRA KẾT NỐI GOOGLE GEMINI AI — DEVSECOPS AGENT")
print("=" * 65)

api_key = settings.GEMINI_API_KEY.strip()

if not api_key or api_key == "your_gemini_api_key_here":
    print("\n❌ CHƯA CẤU HÌNH API KEY!")
    print("👉 Hãy mở file: .env")
    print("👉 Tìm dòng: GEMINI_API_KEY=your_gemini_api_key_here")
    print("👉 Thay bằng API Key thật của bạn.")
    print("=" * 65)
    sys.exit(1)

model_name = settings.GEMINI_MODEL
print(f"\n🔑 Đã tìm thấy API Key trong .env: {api_key[:8]}...{api_key[-4:]}")
print(f"🤖 Model được cấu hình: {model_name}")
print("⏳ Đang gửi request thử nghiệm tới Google AI Studio qua HTTPS REST...")

try:
    genai.configure(api_key=api_key, transport="rest")
    model = genai.GenerativeModel(model_name)
    response = model.generate_content("Chào bạn, hãy xác nhận bạn là AI trợ lý DevSecOps bằng 1 câu ngắn gọn.")
    
    print("\n✅ KẾT NỐI AI THÀNH CÔNG RỰC RỠ! 🎉")
    print(f"💬 Phản hồi từ Gemini: \"{response.text.strip()}\"")
    print("\n👉 Hệ thống 3 AI Agent (Reviewer, Security, QA) giờ đây đã sẵn sàng")
    print(f"   suy luận và phân tích code thật bằng Google Gemini ({model_name})!")
    print("=" * 65)
except Exception as e:
    print(f"\n❌ LỖI KHI GỌI GOOGLE AI API: {e}")
    print("👉 Vui lòng kiểm tra lại cấu hình hoặc kết nối mạng.")
    print("=" * 65)
    sys.exit(1)
