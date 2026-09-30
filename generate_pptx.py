import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

def create_presentation():
    prs = Presentation()

    # Define slide layouts
    title_slide_layout = prs.slide_layouts[0]
    bullet_slide_layout = prs.slide_layouts[1]

    # Helper function to add standard slide
    def add_slide(title_text, bullet_points):
        slide = prs.slides.add_slide(bullet_slide_layout)
        shapes = slide.shapes
        title_shape = shapes.title
        body_shape = shapes.placeholders[1]
        
        title_shape.text = title_text
        
        tf = body_shape.text_frame
        for i, point in enumerate(bullet_points):
            if i == 0:
                p = tf.paragraphs[0]
                p.text = point
            else:
                p = tf.add_paragraph()
                p.text = point
                p.level = 0
        return slide

    # Slide 1: Title
    slide1 = prs.slides.add_slide(title_slide_layout)
    title = slide1.shapes.title
    subtitle = slide1.placeholders[1]
    title.text = "BÁO CÁO TIẾN ĐỘ\nHỌC PHẦN PHÁT TRIỂN ỨNG DỤNG"
    subtitle.text = "Dự án: DevSecOps Multi-Agent System\nTác giả: Trần Thành Đạt\nTháng 11/2024"

    # Slide 2: Nội dung
    add_slide("NỘI DUNG", [
        "1. Giới thiệu đề tài",
        "2. Mục tiêu",
        "3. Kết quả mong đợi",
        "4. Tiến độ thực hiện",
        "   - Tóm tắt tiến độ",
        "   - Các mục tiêu đã đạt được",
        "   - Các vấn đề xảy ra",
        "   - Các biện pháp đã được thực hiện",
        "   - Kế hoạch tiếp theo",
        "   - Đánh giá tiến độ",
        "5. Tài liệu hỗ trợ"
    ])

    # Slide 3: Giới thiệu đề tài
    add_slide("Giới thiệu đề tài", [
        "DevSecOps Multi-Agent System",
        "Hệ thống tự động hóa Code Review và kiểm thử bảo mật bằng Multi-Agent AI.",
        "Sử dụng 3 AI Agent chạy song song:",
        "- Agent 1 (Code Reviewer): Phân tích lỗi logic, code smell.",
        "- Agent 2 (Security Specialist): Quét lỗ hổng bảo mật (OWASP Top 10).",
        "- Agent 3 (QA Engineer): Tự động sinh Unit Test."
    ])

    # Slide 4: Mục tiêu
    add_slide("Mục tiêu", [
        "Tự động phân tích Pull Request trên GitHub thông qua Webhook.",
        "Phát hiện sớm các lỗi logic, lỗ hổng bảo mật ngay trong quá trình review code.",
        "Tự động sinh Unit Test bằng ngôn ngữ Python/NodeJS để đảm bảo độ phủ code.",
        "Điều phối song song nhiều AI Agent nhằm tăng tốc độ xử lý và cải thiện độ chính xác."
    ])

    # Slide 5: Kết quả mong đợi
    add_slide("Kết quả mong đợi", [
        "Xây dựng thành công hệ thống với kiến trúc Sequential & Parallel Pipeline.",
        "Tích hợp ổn định với GitHub Webhook và API.",
        "Tạo ra các báo cáo review chất lượng cao dưới định dạng Markdown tự động cho mỗi Pull Request.",
        "Giao diện Web Dashboard (Frontend) thân thiện để thống kê và theo dõi lịch sử review."
    ])

    # Slide 6: Tóm tắt tiến độ
    add_slide("Tiến độ thực hiện: Tóm tắt tiến độ", [
        "Đã hoàn thành nghiên cứu Multi-Agent, GitHub API và DevSecOps.",
        "Đã thiết kế xong kiến trúc hệ thống và xây dựng Prompt Engineering tập trung.",
        "Đang thực hiện giai đoạn: Lập trình API, hoàn thiện Agent 1 & Agent 2.",
        "Đã xây dựng và pass toàn bộ các kiểm thử Tuần 5 (Sequential Pipeline, GitHub Client, Agent Context)."
    ])

    # Slide 7: Các mục tiêu đã đạt được
    add_slide("Tiến độ thực hiện: Các mục tiêu đã đạt được", [
        "Thiết kế thành công kiến trúc tổng quan (webhook -> orchestrator -> agents).",
        "Hoàn thiện Prompt Engineering (Quét bảo mật OWASP, tự sinh QA AAA pattern).",
        "Xây dựng thành công Sequential Pipeline (Agent 1 truyền dữ liệu cho Agent 2 qua AgentContext).",
        "Tích hợp GitHub Client & xác thực Webhook (HMAC-SHA256).",
        "Xây dựng hệ thống DB cơ sở với SQLAlchemy và FastAPI."
    ])

    # Slide 8: Các vấn đề xảy ra
    add_slide("Tiến độ thực hiện: Các vấn đề xảy ra", [
        "Quản lý trạng thái (state) và truyền dữ liệu liên tục giữa các Agent bất đồng bộ rất phức tạp.",
        "Yêu cầu AI luôn trả về kết quả chuẩn định dạng JSON để hệ thống parse không bị lỗi.",
        "Kết nối GitHub API yêu cầu xử lý rate limit và xác thực khắt khe.",
        "Thiết lập môi trường an toàn (Sandbox) để thực thi Unit Test sinh ra."
    ])

    # Slide 9: Các biện pháp đã được thực hiện
    add_slide("Tiến độ thực hiện: Các biện pháp đã được thực hiện", [
        "Phát triển lớp `AgentContext` để chuẩn hóa việc lưu trữ và truyền tham số giữa các Agent.",
        "Sử dụng Chain-of-thought và định dạng JSON nghiêm ngặt trong System Prompt để hướng dẫn AI.",
        "Sử dụng chữ ký bảo mật HMAC-SHA256 để xác thực Webhook từ GitHub.",
        "Triển khai mock_data để cho phép kiểm thử offline không phụ thuộc vào API hoặc AI Key thật."
    ])

    # Slide 10: Kế hoạch tiếp theo
    add_slide("Tiến độ thực hiện: Kế hoạch tiếp theo", [
        "Hoàn thiện Agent 3 (QA) để hỗ trợ tự động sinh và kiểm thử Unit Test.",
        "Xây dựng cơ chế lưu trữ lịch sử hội thoại và thống kê dữ liệu hệ thống.",
        "Tích hợp giao diện Frontend (Web Dashboard) để hiển thị báo cáo dễ nhìn.",
        "Kiểm thử tổng thể (Integration Test) với dữ liệu thực từ các repository trên GitHub."
    ])

    # Slide 11: Đánh giá tiến độ
    add_slide("Tiến độ thực hiện: Đánh giá tiến độ", [
        "Đã hoàn thành ~60% tổng khối lượng công việc của toàn dự án.",
        "Tiến độ đang bám sát lộ trình dự án (Giai đoạn 3 / Tuần 5).",
        "Hệ thống cốt lõi và cơ chế kết nối các Agent đã hoạt động ổn định (Vượt qua 5/5 test cases tuần 5).",
        "Kiến trúc mở rộng tốt, sẵn sàng để tích hợp thêm các Agent mới trong tương lai."
    ])

    # Slide 12: Tài liệu hỗ trợ
    add_slide("Tiến độ thực hiện: Tài liệu hỗ trợ", [
        "Mã nguồn dự án và README chi tiết.",
        "Bản vẽ kiến trúc hệ thống (`docs/architecture.html`).",
        "Script kiểm thử tự động hệ thống (`backend/test_week5.py`).",
        "Tài liệu tham khảo: OWASP Top 10, GitHub Webhook Docs, Multi-Agent Frameworks."
    ])

    # Slide 13: Thank You
    slide13 = prs.slides.add_slide(title_slide_layout)
    title13 = slide13.shapes.title
    subtitle13 = slide13.placeholders[1]
    title13.text = "Cảm ơn Thầy/Cô và các bạn đã lắng nghe!"
    subtitle13.text = "Trần Thành Đạt\nDự án: DevSecOps Multi-Agent System\nEmail: (Cập nhật sau)"

    pptx_path = "Bao_Cao_Tien_Do_DevSecOps.pptx"
    prs.save(pptx_path)
    print(f"Presentation saved to: {os.path.abspath(pptx_path)}")

if __name__ == "__main__":
    create_presentation()
