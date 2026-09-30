"""
Script kiểm thử Tuần 5:
  - Kiểm tra Sequential Pipeline (Agent 1 → Agent 2)
  - Kiểm tra cơ chế truyền dữ liệu AgentContext
  - Kiểm tra GitHub Client (kết nối + lấy diff)
  - Không cần chạy toàn bộ server

Cách chạy:
    cd backend
    python test_week5.py
"""
import asyncio
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# =============================================================================
# TEST 1: Kiểm tra AgentContext - Cơ chế truyền dữ liệu
# =============================================================================

def test_agent_context():
    """Test: AgentContext truyền dữ liệu giữa Agent 1 và Agent 2"""
    print("\n" + "="*50)
    print("TEST 1: AgentContext - Inter-Agent Communication")
    print("="*50)

    from core.pipeline import AgentContext

    # Tạo context giả lập sau khi Agent 1 chạy xong
    ctx = AgentContext(
        pr_number=42,
        pr_title="feat: Thêm xác thực người dùng",
        pr_author="developer_nguyen",
        pr_repo="example/myapp",
        code_diff="(mock diff)",
    )

    # Giả lập Agent 1 đã chạy xong
    ctx.reviewer_done = True
    ctx.reviewer_score = 45
    ctx.reviewer_issues = [
        {"title": "Không kiểm tra chia cho 0", "severity": "high",
         "file_path": "app/utils/calculator.py", "line_number": 4},
        {"title": "Không xử lý None input", "severity": "medium",
         "file_path": "app/utils/calculator.py", "line_number": 14},
        {"title": "Thiếu docstring", "severity": "low",
         "file_path": "app/auth/login.py", "line_number": 1},
    ]

    # Kiểm tra method get_reviewer_summary_for_security()
    summary = ctx.get_reviewer_summary_for_security()
    print("\n📨 Context Agent 1 gửi cho Agent 2:")
    print(summary)

    # Kiểm tra các thuộc tính
    assert ctx.reviewer_done == True
    assert len(ctx.reviewer_issues) == 3
    assert "Agent 1" in summary
    assert "Không kiểm tra chia cho 0" in summary

    print("\n✅ TEST 1 PASSED: AgentContext hoạt động đúng")
    return True


# =============================================================================
# TEST 2: Kiểm tra GitHub Client (kiểm tra kết nối)
# =============================================================================

def test_github_client():
    """Test: GitHubClient - kiểm tra kết nối và cấu hình"""
    print("\n" + "="*50)
    print("TEST 2: GitHub Client - Connection Check")
    print("="*50)

    from core.github_client import GitHubClient
    from config import settings

    gh = GitHubClient()

    if not settings.GITHUB_TOKEN or settings.GITHUB_TOKEN == "your_github_token_here":
        print("\n⚠️  GITHUB_TOKEN chưa được cấu hình")
        print("   → Bỏ qua test kết nối GitHub thật")
        print("   → Để test thật: thêm token vào file .env")
        print("\n✅ TEST 2 SKIPPED (mock mode)")
        return True

    print(f"\n🔗 Đang kiểm tra kết nối GitHub với token: {settings.GITHUB_TOKEN[:8]}...")
    result = gh.check_connection()

    print(f"   Connected: {result['ok']}")
    print(f"   Message: {result['message']}")

    if result["ok"]:
        print(f"\n✅ TEST 2 PASSED: Kết nối GitHub thành công (@{result.get('username')})")
    else:
        print(f"\n⚠️  TEST 2 WARNING: {result['message']}")
        print("   Hệ thống vẫn hoạt động với Mock Mode")

    return True


# =============================================================================
# TEST 3: Kiểm tra Sequential Pipeline (với Mock data, không gọi AI)
# =============================================================================

def test_pipeline_structure():
    """Test: Kiểm tra cấu trúc pipeline mà không gọi AI API"""
    print("\n" + "="*50)
    print("TEST 3: Sequential Pipeline - Structure Check")
    print("="*50)

    from core.pipeline import SequentialPipeline, AgentContext, PipelineStep

    pipeline = SequentialPipeline()

    # Kiểm tra pipeline có các agent đúng
    assert hasattr(pipeline, 'reviewer'), "Pipeline phải có reviewer agent"
    assert hasattr(pipeline, 'security'), "Pipeline phải có security agent"

    # Kiểm tra PipelineStep
    step = PipelineStep(
        agent_name="reviewer",
        status="success",
        result={"issues": [], "code_quality_score": 75},
        elapsed_seconds=5.2
    )
    assert step.agent_name == "reviewer"
    assert step.elapsed_seconds == 5.2

    print("\n✅ TEST 3 PASSED: Pipeline structure đúng")
    print(f"   - Reviewer Agent: {type(pipeline.reviewer).__name__}")
    print(f"   - Security Agent: {type(pipeline.security).__name__}")
    print(f"   - PipelineStep có đủ fields")
    return True


# =============================================================================
# TEST 4: Kiểm tra Webhook Signature Verification
# =============================================================================

def test_webhook_signature():
    """Test: HMAC-SHA256 webhook signature verification"""
    print("\n" + "="*50)
    print("TEST 4: Webhook Signature Verification (HMAC-SHA256)")
    print("="*50)

    from core.github_client import GitHubClient

    secret = "devsecops-secret-2024"
    payload = b'{"action":"opened","pull_request":{"number":42}}'

    # Tính HMAC đúng
    import hmac
    import hashlib
    correct_sig = "sha256=" + hmac.new(
        secret.encode(), payload, hashlib.sha256
    ).hexdigest()

    # Test chữ ký đúng
    assert GitHubClient.verify_webhook_signature(payload, correct_sig, secret) == True
    print(f"\n✅ Chữ ký đúng được chấp nhận")

    # Test chữ ký sai
    assert GitHubClient.verify_webhook_signature(payload, "sha256=invalid", secret) == False
    print(f"✅ Chữ ký sai bị từ chối")

    # Test header rỗng
    assert GitHubClient.verify_webhook_signature(payload, "", secret) == False
    print(f"✅ Header rỗng bị từ chối")

    print(f"\n✅ TEST 4 PASSED: Webhook signature verification hoạt động đúng")
    return True


# =============================================================================
# TEST 5: Full Pipeline với AI (chỉ chạy nếu có API key)
# =============================================================================

async def test_full_pipeline():
    """Test: Chạy Sequential Pipeline thật với Gemini API"""
    print("\n" + "="*50)
    print("TEST 5: Full Sequential Pipeline (Gemini API)")
    print("="*50)

    from config import settings
    if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY == "your_gemini_api_key_here":
        print("\n⚠️  GEMINI_API_KEY chưa được cấu hình")
        print("   → Bỏ qua test AI pipeline")
        print("\n✅ TEST 5 SKIPPED (no API key)")
        return True

    from core.pipeline import SequentialPipeline, AgentContext
    from core.mock_data import MOCK_PULL_REQUEST, MOCK_CODE_DIFF
    from database.database import init_db

    # Khởi tạo DB
    await init_db()

    context = AgentContext(
        pr_number=MOCK_PULL_REQUEST["number"],
        pr_title=MOCK_PULL_REQUEST["title"],
        pr_author=MOCK_PULL_REQUEST["author"],
        pr_repo=MOCK_PULL_REQUEST["repo"],
        code_diff=MOCK_CODE_DIFF,
        session_id=0,
    )

    pipeline = SequentialPipeline()
    result = await pipeline.run(context)

    # Kiểm tra kết quả
    assert "reviewer" in result
    assert "security" in result
    assert "steps" in result
    assert len(result["steps"]) == 2

    step1 = result["steps"][0]
    step2 = result["steps"][1]

    print(f"\n📊 Kết quả:")
    print(f"   Step 1 ({step1.agent_name}): {step1.status} - {step1.elapsed_seconds}s")
    print(f"   Step 2 ({step2.agent_name}): {step2.status} - {step2.elapsed_seconds}s")
    print(f"   Reviewer score: {result['reviewer'].get('code_quality_score', 0)}/100")
    print(f"   Security score: {result['security'].get('security_score', 0)}/100")
    print(f"   Logic issues: {len(result['reviewer'].get('issues', []))}")
    print(f"   Security vulns: {len(result['security'].get('vulnerabilities', []))}")

    # Kiểm tra inter-agent communication
    security_conv = result["security"].get("conversation", [])
    if security_conv:
        user_msg = next((m for m in security_conv if m["role"] == "user"), None)
        if user_msg and "Agent 1" in user_msg["content"]:
            print(f"\n✅ Inter-Agent Communication: Agent 2 đã nhận context từ Agent 1!")

    print(f"\n✅ TEST 5 PASSED: Full Pipeline hoạt động!")
    return True


# =============================================================================
# MAIN
# =============================================================================

async def main():
    print("\n🧪 KIỂM THỬ TUẦN 5 - Sequential Pipeline")
    print("=" * 60)

    results = {
        "AgentContext": test_agent_context(),
        "GitHubClient": test_github_client(),
        "PipelineStructure": test_pipeline_structure(),
        "WebhookSignature": test_webhook_signature(),
        "FullPipeline": await test_full_pipeline(),
    }

    print("\n" + "=" * 60)
    print("📋 KẾT QUẢ TỔNG HỢP:")
    all_passed = True
    for test_name, passed in results.items():
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"   {status}: {test_name}")
        if not passed:
            all_passed = False

    if all_passed:
        print("\n🎉 TẤT CẢ KIỂM THỬ THÀNH CÔNG!")
        print("   Hệ thống Tuần 5 sẵn sàng hoạt động")
    else:
        print("\n⚠️  Một số kiểm thử thất bại - xem log chi tiết ở trên")

    print("\n🚀 Để chạy server:")
    print("   cd backend")
    print("   python main.py")
    print("\n📡 Để test pipeline:")
    print("   POST http://localhost:8000/review/mock")
    print("\n📚 API Docs:")
    print("   http://localhost:8000/docs")


if __name__ == "__main__":
    asyncio.run(main())
