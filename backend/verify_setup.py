"""
Verify Setup — Kiểm tra kết nối API và môi trường (Tuần 4)
Chạy: python backend/verify_setup.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))

from config import settings


def check_symbol(ok: bool) -> str:
    return "✅" if ok else "❌"


async def verify_all():
    print("\n" + "="*60)
    print("  DevSecOps Multi-Agent — Kiểm tra môi trường (Tuần 4)")
    print("="*60)

    results = {}

    # ─── 1. Kiểm tra cấu hình ───────────────────────────────────────
    print("\n📋 1. Cấu hình:")

    has_gemini = bool(settings.GEMINI_API_KEY and
                      settings.GEMINI_API_KEY != "your_gemini_api_key_here")
    has_github = bool(settings.GITHUB_TOKEN and
                      settings.GITHUB_TOKEN != "your_github_token_here")
    mock_mode = settings.MOCK_MODE

    print(f"   {check_symbol(has_gemini)} GEMINI_API_KEY: {'đã cấu hình' if has_gemini else 'CHƯA CẤU HÌNH'}")
    print(f"   {check_symbol(has_github)} GITHUB_TOKEN  : {'đã cấu hình' if has_github else 'CHƯA CẤU HÌNH'}")
    print(f"   {'🧪' if mock_mode else '🔗'} MOCK_MODE     : {mock_mode}")
    print(f"   ℹ️  AI Model     : {settings.GEMINI_MODEL}")

    results["config"] = has_gemini or mock_mode

    # ─── 2. Kiểm tra thư viện Python ────────────────────────────────
    print("\n📦 2. Thư viện Python:")
    libs = {
        "fastapi": "fastapi",
        "google-generativeai": "google.generativeai",
        "sqlalchemy": "sqlalchemy",
        "PyGithub": "github",
        "pydantic": "pydantic",
        "httpx": "httpx",
        "pytest": "pytest",
    }

    all_installed = True
    for name, module in libs.items():
        try:
            __import__(module)
            print(f"   ✅ {name}")
        except ImportError:
            print(f"   ❌ {name} — Chưa cài đặt! Chạy: pip install {name}")
            all_installed = False

    results["libraries"] = all_installed

    # ─── 3. Kiểm tra kết nối Gemini AI API ──────────────────────────
    print("\n🤖 3. Kết nối Gemini AI API:")
    if has_gemini:
        try:
            import google.generativeai as genai
            genai.configure(api_key=settings.GEMINI_API_KEY)
            model = genai.GenerativeModel(settings.GEMINI_MODEL)
            response = model.generate_content("Say 'OK' in one word.")
            api_ok = bool(response.text)
            print(f"   ✅ Kết nối thành công! Model: {settings.GEMINI_MODEL}")
            print(f"   ℹ️  Response: {response.text.strip()[:50]}")
            results["gemini"] = True
        except Exception as e:
            print(f"   ❌ Lỗi kết nối Gemini: {e}")
            results["gemini"] = False
    else:
        print(f"   ⏭️  Bỏ qua (MOCK_MODE hoặc chưa có API key)")
        results["gemini"] = None

    # ─── 4. Kiểm tra kết nối GitHub API ─────────────────────────────
    print("\n🐙 4. Kết nối GitHub API:")
    if has_github:
        try:
            from github import Github, GithubException
            g = Github(settings.GITHUB_TOKEN)
            user = g.get_user()
            print(f"   ✅ Kết nối thành công! GitHub user: {user.login}")

            if settings.GITHUB_REPO:
                try:
                    repo = g.get_repo(settings.GITHUB_REPO)
                    print(f"   ✅ Repository '{settings.GITHUB_REPO}': {repo.full_name}")
                except GithubException as e:
                    print(f"   ❌ Không truy cập được repo '{settings.GITHUB_REPO}': {e}")

            results["github"] = True
        except Exception as e:
            print(f"   ❌ Lỗi kết nối GitHub: {e}")
            results["github"] = False
    else:
        print(f"   ⏭️  Bỏ qua (chưa có GITHUB_TOKEN)")
        results["github"] = None

    # ─── 5. Kiểm tra Database ────────────────────────────────────────
    print("\n🗄️  5. Database (SQLite):")
    try:
        from database.database import init_db, engine
        await init_db()
        print(f"   ✅ Database khởi tạo thành công")
        print(f"   ℹ️  URL: {settings.DATABASE_URL}")
        results["database"] = True
    except Exception as e:
        print(f"   ❌ Lỗi database: {e}")
        results["database"] = False

    # ─── 6. Kiểm tra Prompts Module ──────────────────────────────────
    print("\n📝 6. Prompt Engineering Module (core/prompts.py):")
    try:
        from core.prompts import (
            REVIEWER_SYSTEM_PROMPT,
            SECURITY_SYSTEM_PROMPT,
            QA_SYSTEM_PROMPT,
            CWE_FAQ_KNOWLEDGE_BASE,
        )
        print(f"   ✅ Reviewer Prompt: {len(REVIEWER_SYSTEM_PROMPT)} ký tự")
        print(f"   ✅ Security Prompt: {len(SECURITY_SYSTEM_PROMPT)} ký tự")
        print(f"   ✅ QA Prompt      : {len(QA_SYSTEM_PROMPT)} ký tự")
        print(f"   ✅ CWE Knowledge  : {len(CWE_FAQ_KNOWLEDGE_BASE)} entries")
        results["prompts"] = True
    except Exception as e:
        print(f"   ❌ Lỗi import prompts: {e}")
        results["prompts"] = False

    # ─── Tóm tắt ─────────────────────────────────────────────────────
    print("\n" + "="*60)
    print("  KẾT QUẢ KIỂM TRA:")
    ok_count = sum(1 for v in results.values() if v is True)
    skip_count = sum(1 for v in results.values() if v is None)
    fail_count = sum(1 for v in results.values() if v is False)

    print(f"   ✅ Thành công: {ok_count}")
    print(f"   ⏭️  Bỏ qua   : {skip_count}")
    print(f"   ❌ Lỗi      : {fail_count}")

    if fail_count == 0:
        print("\n  🎉 Môi trường sẵn sàng! Chạy: python backend/main.py")
    else:
        print("\n  ⚠️  Có lỗi cần khắc phục trước khi chạy hệ thống.")

    print("="*60 + "\n")
    return fail_count == 0


if __name__ == "__main__":
    success = asyncio.run(verify_all())
    sys.exit(0 if success else 1)
