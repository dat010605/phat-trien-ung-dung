# -*- coding: utf-8 -*-
"""
Script tạo Slide Thuyết Trình Báo Cáo Đồ Án Tốt Nghiệp (PowerPoint 15 Slides)
Trường Đại học Lạc Hồng - Khoa Công nghệ Thông tin
Sinh viên: Trần Thành Đạt - MSSV: 123001176 - Lớp: 23CT111
GVHD: Thầy Phan Mạnh Thường
Đề tài: NGHIÊN CỨU VÀ XÂY DỰNG HỆ THỐNG MULTI-AGENT TỰ ĐỘNG HÓA QUY TRÌNH CODE REVIEW VÀ KIỂM THỬ BẢO MẬT (DEVSECOPS)
"""

import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

def build_presentation():
    prs = Presentation()
    # 16:9 Widescreen dimension
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    blank_layout = prs.slide_layouts[6]
    img_dir = r"d:\phát triển ứng dụng\devsecops-multiagent\reports\screenshots"

    # Color definitions
    C_BG_DARK = RGBColor(11, 15, 25)       # #0B0F19
    C_CARD_BG = RGBColor(22, 27, 34)       # #161B22
    C_CARD_BORDER = RGBColor(48, 54, 61)   # #30363D
    C_TEXT_WHITE = RGBColor(248, 250, 252) # #F8FAFC
    C_TEXT_MUTED = RGBColor(148, 163, 184) # #94A3B8
    C_CYAN = RGBColor(56, 189, 248)        # #38BDF8
    C_GREEN = RGBColor(34, 197, 94)        # #22C55E
    C_AMBER = RGBColor(245, 158, 11)       # #F59E0B
    C_RED = RGBColor(248, 113, 113)        # #F87171
    C_PURPLE = RGBColor(168, 85, 247)      # #A855F7

    def add_background(slide):
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
        bg.fill.solid()
        bg.fill.fore_color.rgb = C_BG_DARK
        bg.line.fill.background()
        return bg

    def add_header(slide, tag_text, title_text):
        # Tag pill
        tag_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(8), Inches(0.4))
        tf_tag = tag_box.text_frame
        tf_tag.word_wrap = True
        p_tag = tf_tag.paragraphs[0]
        p_tag.text = tag_text.upper()
        p_tag.font.name = "Arial"
        p_tag.font.size = Pt(10)
        p_tag.font.bold = True
        p_tag.font.color.rgb = C_CYAN

        # Title
        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.75), Inches(11.5), Inches(0.8))
        tf_title = title_box.text_frame
        tf_title.word_wrap = True
        p_title = tf_title.paragraphs[0]
        p_title.text = title_text
        p_title.font.name = "Arial"
        p_title.font.size = Pt(22)
        p_title.font.bold = True
        p_title.font.color.rgb = C_TEXT_WHITE

    def add_footer(slide, current_idx, total_slides=15):
        footer_box = slide.shapes.add_textbox(Inches(0.8), Inches(6.9), Inches(11.733), Inches(0.4))
        tf = footer_box.text_frame
        p = tf.paragraphs[0]
        p.text = f"Trường Đại học Lạc Hồng — Khoa CNTT | Đồ án tốt nghiệp: Trần Thành Đạt (123001176)                                          Slide {current_idx} / {total_slides}"
        p.font.name = "Arial"
        p.font.size = Pt(9.5)
        p.font.color.rgb = RGBColor(100, 116, 139)

    def add_card(slide, left, top, width, height, bg_color=C_CARD_BG, border_color=C_CARD_BORDER):
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
        card.fill.solid()
        card.fill.fore_color.rgb = bg_color
        card.line.color.rgb = border_color
        card.line.width = Pt(1)
        return card

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 1: TRANG TIÊU ĐỀ (COVER SLIDE)
    # ══════════════════════════════════════════════════════════════════════════
    s1 = prs.slides.add_slide(blank_layout)
    add_background(s1)

    # University Header
    uni_box = s1.shapes.add_textbox(Inches(0.8), Inches(0.8), Inches(11.733), Inches(0.9))
    tf1 = uni_box.text_frame
    p1 = tf1.paragraphs[0]
    p1.text = "TRƯỜNG ĐẠI HỌC LẠC HỒNG — KHOA CÔNG NGHỆ THÔNG TIN"
    p1.font.name = "Arial"
    p1.font.size = Pt(14)
    p1.font.bold = True
    p1.font.color.rgb = C_CYAN

    p1_sub = tf1.add_paragraph()
    p1_sub.text = "BÁO CÁO ĐỒ ÁN TỐT NGHIỆP / PHÁT TRIỂN ỨNG DỤNG"
    p1_sub.font.name = "Arial"
    p1_sub.font.size = Pt(12)
    p1_sub.font.bold = True
    p1_sub.font.color.rgb = C_AMBER

    # Title Card Main
    add_card(s1, Inches(0.8), Inches(1.9), Inches(11.733), Inches(2.6), bg_color=RGBColor(15, 23, 42), border_color=C_CYAN)
    title_box = s1.shapes.add_textbox(Inches(1.1), Inches(2.1), Inches(11.133), Inches(2.2))
    tf_t = title_box.text_frame
    tf_t.word_wrap = True
    pt = tf_t.paragraphs[0]
    pt.text = "NGHIÊN CỨU VÀ XÂY DỰNG HỆ THỐNG MULTI-AGENT\nTỰ ĐỘNG HÓA QUY TRÌNH CODE REVIEW\nVÀ KIỂM THỬ BẢO MẬT (DEVSECOPS)"
    pt.font.name = "Arial"
    pt.font.size = Pt(24)
    pt.font.bold = True
    pt.font.color.rgb = C_TEXT_WHITE
    pt.alignment = PP_ALIGN.CENTER

    # Student & Advisor Cards (2 Columns)
    add_card(s1, Inches(0.8), Inches(4.8), Inches(5.7), Inches(1.8))
    st_box = s1.shapes.add_textbox(Inches(1.0), Inches(4.9), Inches(5.3), Inches(1.6))
    tf_st = st_box.text_frame
    p = tf_st.paragraphs[0]
    p.text = "👤 SINH VIÊN THỰC HIỆN:"
    p.font.name = "Arial"
    p.font.size = Pt(12)
    p.font.bold = True
    p.font.color.rgb = C_GREEN

    p_name = tf_st.add_paragraph()
    p_name.text = "Trần Thành Đạt"
    p_name.font.name = "Arial"
    p_name.font.size = Pt(18)
    p_name.font.bold = True
    p_name.font.color.rgb = C_TEXT_WHITE

    p_mssv = tf_st.add_paragraph()
    p_mssv.text = "MSSV: 123001176  |  Lớp: 23CT111"
    p_mssv.font.name = "Arial"
    p_mssv.font.size = Pt(13)
    p_mssv.font.color.rgb = C_TEXT_MUTED

    add_card(s1, Inches(6.833), Inches(4.8), Inches(5.7), Inches(1.8))
    adv_box = s1.shapes.add_textbox(Inches(7.033), Inches(4.9), Inches(5.3), Inches(1.6))
    tf_adv = adv_box.text_frame
    p = tf_adv.paragraphs[0]
    p.text = "🎓 GIẢNG VIÊN HƯỚNG DẪN:"
    p.font.name = "Arial"
    p.font.size = Pt(12)
    p.font.bold = True
    p.font.color.rgb = C_CYAN

    p_aname = tf_adv.add_paragraph()
    p_aname.text = "Phan Mạnh Thường"
    p_aname.font.name = "Arial"
    p_aname.font.size = Pt(18)
    p_aname.font.bold = True
    p_aname.font.color.rgb = C_TEXT_WHITE

    p_dept = tf_adv.add_paragraph()
    p_dept.text = "Khoa Công nghệ Thông tin — Trường ĐH Lạc Hồng"
    p_dept.font.name = "Arial"
    p_dept.font.size = Pt(13)
    p_dept.font.color.rgb = C_TEXT_MUTED

    add_footer(s1, 1)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 2: BỐI CẢNH & TÍNH CẤP THIẾT (CONTEXT & SHIFT-LEFT)
    # ══════════════════════════════════════════════════════════════════════════
    s2 = prs.slides.add_slide(blank_layout)
    add_background(s2)
    add_header(s2, "Chương 1: Tổng quan đề tài", "Bối Cảnh & Xu Hướng Dịch Chuyển Bảo Mật (Shift-Left Security)")

    # 3 Stat Cards
    add_card(s2, Inches(0.8), Inches(1.7), Inches(3.64), Inches(2.2))
    b = s2.shapes.add_textbox(Inches(1.0), Inches(1.9), Inches(3.24), Inches(1.8))
    tf = b.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "Tốc Độ CI/CD"; p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = C_CYAN
    p2 = tf.add_paragraph(); p2.text = "Hàng trăm PRs/ngày"; p2.font.size = Pt(20); p2.font.bold = True; p2.font.color.rgb = C_TEXT_WHITE
    p3 = tf.add_paragraph(); p3.text = "Áp lực phát hành nhanh khiến quy trình kiểm tra chất lượng và an ninh mã nguồn dễ bị bỏ ngỏ."; p3.font.size = Pt(11); p3.font.color.rgb = C_TEXT_MUTED

    add_card(s2, Inches(4.84), Inches(1.7), Inches(3.64), Inches(2.2))
    b = s2.shapes.add_textbox(Inches(5.04), Inches(1.9), Inches(3.24), Inches(1.8))
    tf = b.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "Chi Phí Khắc Phục Lỗi"; p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = C_RED
    p2 = tf.add_paragraph(); p2.text = "Gấp 30 – 60 lần"; p2.font.size = Pt(20); p2.font.bold = True; p2.font.color.rgb = C_TEXT_WHITE
    p3 = tf.add_paragraph(); p3.text = "Theo NIST: Sửa một lỗ hổng bảo mật tại Production đắt gấp 60 lần so với lúc đang viết mã nguồn."; p3.font.size = Pt(11); p3.font.color.rgb = C_TEXT_MUTED

    add_card(s2, Inches(8.88), Inches(1.7), Inches(3.64), Inches(2.2))
    b = s2.shapes.add_textbox(Inches(9.08), Inches(1.9), Inches(3.24), Inches(1.8))
    tf = b.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "Xu Hướng DevSecOps"; p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = C_GREEN
    p2 = tf.add_paragraph(); p2.text = "Shift-Left Security"; p2.font.size = Pt(20); p2.font.bold = True; p2.font.color.rgb = C_TEXT_WHITE
    p3 = tf.add_paragraph(); p3.text = "Đưa kiểm thử an ninh vào ngay thời điểm tạo Pull Request, hỗ trợ dev sửa lỗi tức thì."; p3.font.size = Pt(11); p3.font.color.rgb = C_TEXT_MUTED

    # Bottom Explanation Card
    add_card(s2, Inches(0.8), Inches(4.2), Inches(11.733), Inches(2.4))
    b = s2.shapes.add_textbox(Inches(1.1), Inches(4.4), Inches(11.133), Inches(2.0))
    tf = b.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = "💡 TẠI SAO CẦN TỰ ĐỘNG HÓA REVIEW CODE BẰNG AI ĐA TÁC TỬ?"
    p.font.size = Pt(14); p.font.bold = True; p.font.color.rgb = C_AMBER
    bullets = [
        "• Việc duyệt code thủ công tốn hàng giờ của Senior Dev và dễ bỏ lọt lỗ hổng khi mệt mỏi hoặc thiếu chuyên môn AppSec.",
        "• Công cụ quét tĩnh (SAST) cũ báo động giả (False Positives) tới 35-50%, gây tê liệt lòng tin của lập trình viên (Alert Fatigue).",
        "• Sử dụng Multi-Agent AI kết hợp chạy kiểm thử Sandbox mang lại giải pháp đột phá: Bắt trúng lỗi thật, loại bỏ cảnh báo giả."
    ]
    for bullet in bullets:
        pb = tf.add_paragraph()
        pb.text = bullet
        pb.font.size = Pt(12)
        pb.font.color.rgb = C_TEXT_WHITE

    add_footer(s2, 2)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 3: CÁC THÁCH THỨC & ĐIỂM NGHẼN (THE CHALLENGES)
    # ══════════════════════════════════════════════════════════════════════════
    s3 = prs.slides.add_slide(blank_layout)
    add_background(s3)
    add_header(s3, "Chương 1: Tổng quan đề tài", "4 Điểm Nghẽn Lớn Của Quy Trình Review & Bảo Mật Hiện Tại")

    challenges = [
        ("1. Rà Soát Thủ Công (Manual Review)", C_AMBER, [
            "Tốn kém nhân lực chất lượng cao (Senior / Tech Lead).",
            "Dễ bỏ sót lỗi do mệt mỏi, áp lực tiến độ bàn giao.",
            "Thiếu tính nhất quán trong tiêu chuẩn đánh giá mã."
        ]),
        ("2. Công Cụ SAST Cổ Điển (Regex/AST)", C_RED, [
            "Tỷ lệ Cảnh Báo Giả (False Positives) cực cao: 35% - 50%.",
            "Gây kiệt sức vì cảnh báo (Alert Fatigue), dev lờ đi cảnh báo.",
            "Bất lực trước lỗi Logic kinh doanh (chia cho 0, vòng lặp vô tận)."
        ]),
        ("3. AI Đơn Tác Tử (Single-Agent LLM)", C_PURPLE, [
            "Dễ mắc hiện tượng ảo giác (Hallucination), tự bịa ra lỗi.",
            "Không cân bằng được giữa logic thuật toán và bảo mật khắt khe.",
            "Thiếu môi trường thực thi để chứng minh kết luận là đúng."
        ]),
        ("4. Tắc Nghẽn Webhook Tải Cao", C_CYAN, [
            "Khi nhiều PR gửi đến đồng thời, server tuần tự dễ bị Timeout.",
            "Đứt gãy luồng CI/CD tự động của tổ chức.",
            "Cần một cơ chế hàng đợi phi nghẽn (Non-blocking Queue)."
        ])
    ]

    for idx, (title, color, items) in enumerate(challenges):
        x = Inches(0.8 + (idx % 2) * 5.95)
        y = Inches(1.7 + (idx // 2) * 2.5)
        add_card(s3, x, y, Inches(5.75), Inches(2.3))
        tb = s3.shapes.add_textbox(x + Inches(0.2), y + Inches(0.15), Inches(5.35), Inches(2.0))
        tf = tb.text_frame
        tf.word_wrap = True
        pt = tf.paragraphs[0]
        pt.text = title
        pt.font.size = Pt(13)
        pt.font.bold = True
        pt.font.color.rgb = color
        for it in items:
            p = tf.add_paragraph()
            p.text = "• " + it
            p.font.size = Pt(11)
            p.font.color.rgb = C_TEXT_WHITE

    add_footer(s3, 3)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 4: MỤC TIÊU & GIẢI PHÁP ĐỀ XUẤT (GOALS & SOLUTION)
    # ══════════════════════════════════════════════════════════════════════════
    s4 = prs.slides.add_slide(blank_layout)
    add_background(s4)
    add_header(s4, "Chương 1: Tổng quan đề tài", "Giải Pháp Đột Phá: Hệ Thống DevSecOps Multi-Agent Tự Động Hóa")

    solutions = [
        ("🤖 Kiến Trúc 3 Agent Chuyên Trách", "Phân công lao động rõ ràng: Agent 1 (Logic Reviewer), Agent 2 (Security OWASP/CWE), Agent 3 (QA Sandbox Tester).", C_CYAN),
        ("⚖️ Tranh Luận & Đồng Thuận 5 Vòng", "Cơ chế đối chất đa chiều: các Agent phản biện và dùng chứng cứ thực nghiệm để thống nhất kết luận, loại bỏ False Positives.", C_AMBER),
        ("🧪 Xác Thực Thực Nghiệm Trong Sandbox", "Agent 3 tự động sinh Unit Test pytest và chạy trong môi trường cô lập để thu thập runtime evidence xác thực lỗi 100%.", C_GREEN),
        ("⚡ Hàng Đợi Bất Đồng Bộ & Webhook Tải Cao", "FastAPI kết hợp AsyncPRQueue phản hồi Webhook tức thì (<15ms) và điều phối Worker Pool xử lý ngầm mượt mà.", C_PURPLE),
        ("📊 Dashboard Trực Quan 4 Màn Hình", "Giao diện Dark Mode chuẩn mực: theo dõi KPI, tra cứu FAQ, xem chi tiết PR 2 cột song song và Live AI Chat hỏi đáp trực tiếp.", C_CYAN)
    ]

    for idx, (title, desc, color) in enumerate(solutions):
        y = Inches(1.6 + idx * 1.0)
        add_card(s4, Inches(0.8), y, Inches(11.733), Inches(0.88))
        tb = s4.shapes.add_textbox(Inches(1.0), y + Inches(0.08), Inches(11.333), Inches(0.72))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = title
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = color
        p_sub = tf.add_paragraph()
        p_sub.text = desc
        p_sub.font.size = Pt(11)
        p_sub.font.color.rgb = C_TEXT_WHITE

    add_footer(s4, 4)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 5: KIẾN TRÚC TỔNG THỂ HỆ THỐNG (SYSTEM ARCHITECTURE)
    # ══════════════════════════════════════════════════════════════════════════
    s5 = prs.slides.add_slide(blank_layout)
    add_background(s5)
    add_header(s5, "Chương 3: Phân tích & Thiết kế", "Kiến Trúc Tổng Thể Hệ Thống Multi-Agent DevSecOps")

    # Left: Image
    arch_img = os.path.join(img_dir, "system_architecture_diagram.png")
    if os.path.exists(arch_img):
        s5.shapes.add_picture(arch_img, Inches(0.8), Inches(1.6), width=Inches(6.8))

    # Right: Description Card
    add_card(s5, Inches(7.8), Inches(1.6), Inches(4.733), Inches(5.0))
    tb = s5.shapes.add_textbox(Inches(8.0), Inches(1.8), Inches(4.333), Inches(4.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "5 PHÂN HỆ CỐT LÕI:"; p.font.size = Pt(14); p.font.bold = True; p.font.color.rgb = C_CYAN
    arch_bullets = [
        ("1. Git Platform & Webhook:", "Lắng nghe Pull Request từ GitHub/GitLab, xác thực chữ ký HMAC SHA-256 an toàn."),
        ("2. Async Queue Gateway:", "FastAPI tiếp nhận và phản hồi HTTP 202 ACK ngay lập tức (<15ms), đệm tác vụ vào hàng đợi."),
        ("3. Multi-Agent Engine:", "Bộ 3 Agent (Reviewer, Security, QA) giao tiếp qua Gemini 3.5 Flash Lite và tranh luận 5 vòng."),
        ("4. Runtime Sandbox:", "Môi trường thực thi Pytest cô lập tiến trình và ngắt mạng để thu thập chứng cứ runtime."),
        ("5. Database & Dashboard:", "SQLAlchemy ORM (SQLite/PostgreSQL) lưu trữ lịch sử, cấp dữ liệu cho Web Dashboard 4 màn hình.")
    ]
    for b_title, b_desc in arch_bullets:
        pb = tf.add_paragraph()
        pb.text = b_title
        pb.font.size = Pt(11); pb.font.bold = True; pb.font.color.rgb = C_AMBER
        pb_desc = tf.add_paragraph()
        pb_desc.text = b_desc
        pb_desc.font.size = Pt(10); pb_desc.font.color.rgb = C_TEXT_WHITE

    add_footer(s5, 5)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 6: BỘ BA AGENT CHUYÊN BIỆT (THE 3 AGENTS)
    # ══════════════════════════════════════════════════════════════════════════
    s6 = prs.slides.add_slide(blank_layout)
    add_background(s6)
    add_header(s6, "Chương 2 & 3: Thiết kế Agent", "Bộ Ba Agent Chuyên Biệt — Phân Công Lao Động Khoa Học")

    agents = [
        ("AGENT 1: CODE REVIEWER", "Chuyên Gia Kiến Trúc & Logic", C_CYAN, [
            "Vai trò: Kỹ sư kiến trúc phần mềm cao cấp.",
            "Tập trung: Phân tích luồng điều khiển, Clean Code.",
            "Phát hiện lỗi logic: Chia cho 0 (ZeroDivisionError), vòng lặp vô hạn, sai điều kiện biên.",
            "Phát hiện rò rỉ tài nguyên: Chưa đóng kết nối DB, file handle không giải phóng.",
            "Cấu hình: Gemini 3.5 Flash Lite (Temp = 0.2)."
        ]),
        ("AGENT 2: SECURITY SPECIALIST", "Chuyên Gia An Toàn Thông Tin", C_RED, [
            "Vai trò: Chuyên gia thẩm định bảo mật AppSec.",
            "Tập trung: Bóc tách luồng dữ liệu (Input → Sanitization → Sink).",
            "Chuẩn đối chiếu: OWASP Top 10 và CWE Matrix.",
            "Phát hiện: SQL Injection (CWE-89), XSS (CWE-79), Hardcoded Secrets (CWE-798).",
            "Cấu hình: Gemini 3.5 Flash Lite (Temp = 0.1, cực kỳ chuẩn xác)."
        ]),
        ("AGENT 3: QA SANDBOX TESTER", "Kỹ Sư Kiểm Thử Thực Nghiệm", C_GREEN, [
            "Vai trò: Trọng tài thực nghiệm độc lập.",
            "Tập trung: Tự động sinh kịch bản Unit Test Pytest.",
            "Thực thi cô lập: Chạy trong Sandbox Subprocess cắt mạng hoàn toàn.",
            "Đưa ra bằng chứng: Test FAIL = Lỗi thật 100%; Test PASS = Cảnh báo sai.",
            "Định đoạt: Triệt tiêu mọi nghi ngờ và nhận định ảo giác."
        ])
    ]

    for idx, (title, role, color, items) in enumerate(agents):
        x = Inches(0.8 + idx * 3.95)
        add_card(s6, x, Inches(1.6), Inches(3.8), Inches(5.0))
        tb = s6.shapes.add_textbox(x + Inches(0.2), Inches(1.8), Inches(3.4), Inches(4.6))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]; p.text = title; p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = color
        pr = tf.add_paragraph(); pr.text = role; pr.font.size = Pt(10.5); pr.font.bold = True; pr.font.color.rgb = C_AMBER
        for it in items:
            pi = tf.add_paragraph()
            pi.text = "• " + it
            pi.font.size = Pt(10.5)
            pi.font.color.rgb = C_TEXT_WHITE

    add_footer(s6, 6)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 7: CƠ CHẾ TRANH LUẬN 5 VÒNG (5-ROUND DEBATE PROTOCOL)
    # ══════════════════════════════════════════════════════════════════════════
    s7 = prs.slides.add_slide(blank_layout)
    add_background(s7)
    add_header(s7, "Chương 2 & 3: Thiết kế giải thuật", "Cơ Chế Tranh Luận & Đồng Thuận 5 Vòng (Multi-Agent Debate)")

    rounds = [
        ("Vòng 1: Quét Độc Lập", "Agent 1 & 2", "Quét độc lập trên mã diff, lập danh sách phát hiện sơ bộ mà chưa trao đổi với nhau nhằm giữ sự khách quan."),
        ("Vòng 2: Chất Vấn Chéo", "Agent 1 ⇄ Agent 2", "Hai Agent đọc báo cáo của nhau. Agent 1 chất vấn tính khai thác của lỗi bảo mật; Agent 2 chất vấn tác động an ninh của lỗi logic."),
        ("Vòng 3: Đưa Ra Bằng Chứng", "Agent 3 (QA Sandbox)", "Agent 3 tự động viết Unit Test Pytest mô phỏng đúng payload tấn công và chạy thực tế trong Sandbox cô lập."),
        ("Vòng 4: Điều Chỉnh Quan Điểm", "Agent 1, 2, 3", "Căn cứ vào kết quả Unit Test (Pass/Fail), các Agent thừa nhận lỗi thật hoặc hủy bỏ các cảnh báo sai (Triệt tiêu False Positives)."),
        ("Vòng 5: Đồng Thuận Báo Cáo", "Orchestrator", "Tổng hợp biên bản, thống nhất điểm chất lượng (1-10), xuất Final Report Markdown gửi tự động lên GitHub.")
    ]

    for idx, (r_name, r_actor, r_desc) in enumerate(rounds):
        y = Inches(1.6 + idx * 1.0)
        add_card(s7, Inches(0.8), y, Inches(11.733), Inches(0.88))
        tb = s7.shapes.add_textbox(Inches(1.0), y + Inches(0.08), Inches(11.333), Inches(0.72))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = f"{r_name}  [{r_actor}]"
        p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = C_CYAN
        p_sub = tf.add_paragraph()
        p_sub.text = r_desc
        p_sub.font.size = Pt(10.5); p_sub.font.color.rgb = C_TEXT_WHITE

    add_footer(s7, 7)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 8: HÀNG ĐỢI ASYNC QUEUE & XỬ LÝ TẢI CAO (WEEK 10)
    # ══════════════════════════════════════════════════════════════════════════
    s8 = prs.slides.add_slide(blank_layout)
    add_background(s8)
    add_header(s8, "Chương 3 & 4: Tối ưu bất đồng bộ", "Xử Lý Bất Đồng Bộ Hàng Đợi (Async Queue & Worker Pool)")

    # 3 Metrics Callouts
    metrics = [
        ("Thời Gian Phản Hồi Webhook", "< 15 ms", "HTTP 202 Accepted tức thì, không làm nghẽn GitHub Webhooks.", C_GREEN),
        ("Bể Xử Lý Song Song", "3 Workers Pool", "Worker-1, Worker-2, Worker-3 chạy nền liên tục tiếp nhận công việc.", C_CYAN),
        ("Thời Gian 3 Agent Phân Tích", "~ 915 ms", "3 Agent và 5 vòng tranh luận hoàn tất trong chưa đầy 1 giây.", C_AMBER)
    ]
    for idx, (m_title, m_val, m_desc, m_color) in enumerate(metrics):
        x = Inches(0.8 + idx * 3.95)
        add_card(s8, x, Inches(1.6), Inches(3.8), Inches(2.3))
        tb = s8.shapes.add_textbox(x + Inches(0.2), Inches(1.75), Inches(3.4), Inches(2.0))
        tf = tb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]; p.text = m_title; p.font.size = Pt(12); p.font.bold = True; p.font.color.rgb = C_TEXT_MUTED
        pv = tf.add_paragraph(); pv.text = m_val; pv.font.size = Pt(26); pv.font.bold = True; pv.font.color.rgb = m_color
        pd = tf.add_paragraph(); pd.text = m_desc; pd.font.size = Pt(10.5); pd.font.color.rgb = C_TEXT_WHITE

    # Lower Card: How Async Works
    add_card(s8, Inches(0.8), Inches(4.2), Inches(11.733), Inches(2.4))
    tb = s8.shapes.add_textbox(Inches(1.1), Inches(4.4), Inches(11.133), Inches(2.0))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "⚡ CƠ CHẾ GIẢI QUYẾT TRIỆT ĐỂ BÀI TOÁN TIMEOUT KHI DỒN TẢI:"; p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = C_CYAN
    q_points = [
        "• Producer-Consumer Pattern: API Gateway chỉ đóng vai trò đẩy việc vào bộ đệm `asyncio.Queue` và trả về mã thành công.",
        "• Decoupling: Quá trình AI gọi Google Gemini và chạy Pytest được cách ly hoàn toàn ở luồng ngầm của Worker Pool.",
        "• Performance Logging: Từng mili-giây (Wait time & Exec time) được ghi nhận tự động vào `logs/week10_dashboard_async.log`."
    ]
    for qp in q_points:
        p = tf.add_paragraph()
        p.text = qp
        p.font.size = Pt(11.5)
        p.font.color.rgb = C_TEXT_WHITE

    add_footer(s8, 8)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 9: CƠ SỞ DỮ LIỆU & PHÂN QUYỀN RBAC (DATABASE & RBAC)
    # ══════════════════════════════════════════════════════════════════════════
    s9 = prs.slides.add_slide(blank_layout)
    add_background(s9)
    add_header(s9, "Chương 3: Phân tích & Thiết kế", "Cơ Sở Dữ Liệu PostgreSQL & Phân Quyền Vai Trò (RBAC)")

    erd_img = os.path.join(img_dir, "database_erd.png")
    if os.path.exists(erd_img):
        s9.shapes.add_picture(erd_img, Inches(0.8), Inches(1.6), width=Inches(6.6))

    # Right: RBAC Card
    add_card(s9, Inches(7.6), Inches(1.6), Inches(4.933), Inches(5.0))
    tb = s9.shapes.add_textbox(Inches(7.8), Inches(1.8), Inches(4.533), Inches(4.6))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "PHÂN QUYỀN TRUY CẬP (RBAC):"; p.font.size = Pt(14); p.font.bold = True; p.font.color.rgb = C_CYAN

    rbac_points = [
        ("💻 Lập Trình Viên (Developer - dev_nguyen):", "Chỉ xem các PR thuộc về mình, tra cứu FAQ, xem code sửa nhanh và hỏi đáp trực tiếp với trợ lý AI."),
        ("🛡️ Quản Trị Viên An Ninh (Security Lead - sec_lead):", "Toàn quyền xem mọi PR, quản lý cấu hình Webhook, bật/tắt tự động quét Repo, cài đặt PAT và xem Audit Log."),
        ("🐘 Sẵn Sàng Cho VPS Linux (PostgreSQL):", "Dùng SQLAlchemy ORM chuẩn Twelve-Factor App, kết nối `asyncpg` hiệu năng cao, chống Database Lock khi tải nặng.")
    ]
    for r_title, r_desc in rbac_points:
        p1 = tf.add_paragraph(); p1.text = r_title; p1.font.size = Pt(11); p1.font.bold = True; p1.font.color.rgb = C_AMBER
        p2 = tf.add_paragraph(); p2.text = r_desc; p2.font.size = Pt(10.5); p2.font.color.rgb = C_TEXT_WHITE

    add_footer(s9, 9)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 10: GIAO DIỆN SẢN PHẨM - MÀN HÌNH 1 & 2 (DASHBOARD & PR 2 CỘT)
    # ══════════════════════════════════════════════════════════════════════════
    s10 = prs.slides.add_slide(blank_layout)
    add_background(s10)
    add_header(s10, "Chương 4: Hiện thực hóa sản phẩm", "Giao Diện Web Dashboard: Màn Hình 1 & Màn Hình 2 (2 Cột PR)")

    # Left: Screen 1
    add_card(s10, Inches(0.8), Inches(1.6), Inches(5.7), Inches(5.0))
    s1_img = os.path.join(img_dir, "screen_dashboard.png")
    if os.path.exists(s1_img):
        s10.shapes.add_picture(s1_img, Inches(0.9), Inches(1.7), width=Inches(5.5))
    tb1 = s10.shapes.add_textbox(Inches(0.9), Inches(5.6), Inches(5.5), Inches(0.9))
    tf1 = tb1.text_frame; tf1.word_wrap = True
    p = tf1.paragraphs[0]; p.text = "Màn hình 1: Tổng Quan & Thống Kê FAQ"; p.font.size = Pt(12); p.font.bold = True; p.font.color.rgb = C_CYAN
    p_desc = tf1.add_paragraph(); p_desc.text = "4 thẻ KPI, Biểu đồ Chart.js Doughnut, Bảng FAQ đối chiếu Code Sai vs Code Chuẩn."; p_desc.font.size = Pt(10); p_desc.font.color.rgb = C_TEXT_WHITE

    # Right: Screen 2
    add_card(s10, Inches(6.833), Inches(1.6), Inches(5.7), Inches(5.0))
    s2_img = os.path.join(img_dir, "screen_prs.png")
    if os.path.exists(s2_img):
        s10.shapes.add_picture(s2_img, Inches(6.933), Inches(1.7), width=Inches(5.5))
    tb2 = s10.shapes.add_textbox(Inches(6.933), Inches(5.6), Inches(5.5), Inches(0.9))
    tf2 = tb2.text_frame; tf2.word_wrap = True
    p = tf2.paragraphs[0]; p.text = "Màn hình 2: Danh Sách & Chi Tiết 2 Cột PR"; p.font.size = Pt(12); p.font.bold = True; p.font.color.rgb = C_GREEN
    p_desc = tf2.add_paragraph(); p_desc.text = "Cột trái: Luồng 3 Agent đối thoại 5 vòng | Cột phải: Bản Final Report Markdown tự động."; p_desc.font.size = Pt(10); p_desc.font.color.rgb = C_TEXT_WHITE

    add_footer(s10, 10)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 11: GIAO DIỆN SẢN PHẨM - MÀN HÌNH 3 & 4 (LIVE CHAT & SETTINGS)
    # ══════════════════════════════════════════════════════════════════════════
    s11 = prs.slides.add_slide(blank_layout)
    add_background(s11)
    add_header(s11, "Chương 4: Hiện thực hóa sản phẩm", "Giao Diện Web Dashboard: Màn Hình 3 (Live Chat) & Màn Hình 4")

    # Left: Screen 3
    add_card(s11, Inches(0.8), Inches(1.6), Inches(5.7), Inches(5.0))
    s3_img = os.path.join(img_dir, "screen_history_chat.png")
    if os.path.exists(s3_img):
        s11.shapes.add_picture(s3_img, Inches(0.9), Inches(1.7), width=Inches(5.5))
    tb1 = s11.shapes.add_textbox(Inches(0.9), Inches(5.6), Inches(5.5), Inches(0.9))
    tf1 = tb1.text_frame; tf1.word_wrap = True
    p = tf1.paragraphs[0]; p.text = "Màn hình 3: Lịch Sử Lỗi & Live AI Chat Advisor"; p.font.size = Pt(12); p.font.bold = True; p.font.color.rgb = C_PURPLE
    p_desc = tf1.add_paragraph(); p_desc.text = "Bộ lọc Severity/Repo, Khung Chat trực tiếp kết nối Google Gemini tư vấn vá lỗi 24/7."; p_desc.font.size = Pt(10); p_desc.font.color.rgb = C_TEXT_WHITE

    # Right: Screen 4
    add_card(s11, Inches(6.833), Inches(1.6), Inches(5.7), Inches(5.0))
    s4_img = os.path.join(img_dir, "screen_settings.png")
    if os.path.exists(s4_img):
        s11.shapes.add_picture(s4_img, Inches(6.933), Inches(1.7), width=Inches(5.5))
    tb2 = s11.shapes.add_textbox(Inches(6.933), Inches(5.6), Inches(5.5), Inches(0.9))
    tf2 = tb2.text_frame; tf2.word_wrap = True
    p = tf2.paragraphs[0]; p.text = "Màn hình 4: Cấu Hình Repositories & Webhook"; p.font.size = Pt(12); p.font.bold = True; p.font.color.rgb = C_AMBER
    p_desc = tf2.add_paragraph(); p_desc.text = "Công tắc Toggle Auto-scan từng repo, cấu hình Personal Access Token, Secret và Sandbox."; p_desc.font.size = Pt(10); p_desc.font.color.rgb = C_TEXT_WHITE

    add_footer(s11, 11)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 12: THIẾT KẾ BỘ BENCHMARK THỬ NGHIỆM (EXPERIMENTAL SETUP)
    # ══════════════════════════════════════════════════════════════════════════
    s12 = prs.slides.add_slide(blank_layout)
    add_background(s12)
    add_header(s12, "Chương 5: Đánh giá độ chính xác", "Thiết Kế Bộ Dữ Liệu Kiểm Thử Chuẩn (100 Kịch Bản Mã Nguồn)")

    # 2 Big Cards
    add_card(s12, Inches(0.8), Inches(1.6), Inches(5.7), Inches(5.0))
    tb1 = s12.shapes.add_textbox(Inches(1.0), Inches(1.8), Inches(5.3), Inches(4.6))
    tf1 = tb1.text_frame; tf1.word_wrap = True
    p = tf1.paragraphs[0]; p.text = "50 MẪU CHỨA LỖI (VULNERABLE):"; p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = C_RED
    v_items = [
        ("15 Mẫu SQL Injection (CWE-89):", "Nối chuỗi trực tiếp input vào câu truy vấn SQLite/PostgreSQL, f-string query bypass."),
        ("15 Mẫu Cross-Site Scripting (CWE-79):", "Render HTML không qua kiểm duyệt (Unsanitized Input), chèn script thẻ <script>."),
        ("10 Mẫu Lỗi Logic (CWE-369):", "Chia cho 0 khi giỏ hàng rỗng, vòng lặp vô tận khi xử lý ngoại lệ, vi phạm điều kiện biên."),
        ("10 Mẫu Lộ Mã Bí Mật (CWE-798):", "Hardcode API Key, Database Secret, JWT Token trực tiếp vào file config.")
    ]
    for vi_t, vi_d in v_items:
        p1 = tf1.add_paragraph(); p1.text = vi_t; p1.font.size = Pt(11); p1.font.bold = True; p1.font.color.rgb = C_TEXT_WHITE
        p2 = tf1.add_paragraph(); p2.text = vi_d; p2.font.size = Pt(10); p2.font.color.rgb = C_TEXT_MUTED

    add_card(s12, Inches(6.833), Inches(1.6), Inches(5.7), Inches(5.0))
    tb2 = s12.shapes.add_textbox(Inches(7.033), Inches(1.8), Inches(5.3), Inches(4.6))
    tf2 = tb2.text_frame; tf2.word_wrap = True
    p = tf2.paragraphs[0]; p.text = "50 MẪU AN TOÀN (BENIGN CLEAN):"; p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = C_GREEN
    b_items = [
        ("15 Mẫu SQL An Toàn:", "Sử dụng Parameterized Query / Prepared Statement (%s / ?) chuẩn mực."),
        ("15 Mẫu XSS Đã Được Lọc:", "Sử dụng hàm html.escape() lọc sạch ký tự đặc biệt (<, >, \") trước khi trả về client."),
        ("10 Mẫu Logic Đã Bắt Ngoại Lệ:", "Có khối try/except ZeroDivisionError và kiểm tra điều kiện biên `if total == 0`."),
        ("10 Mẫu Đọc Biến Môi Trường:", "Đọc khóa bí mật an toàn từ os.getenv() theo chuẩn Twelve-Factor App.")
    ]
    for bi_t, bi_d in b_items:
        p1 = tf2.add_paragraph(); p1.text = bi_t; p1.font.size = Pt(11); p1.font.bold = True; p1.font.color.rgb = C_TEXT_WHITE
        p2 = tf2.add_paragraph(); p2.text = bi_d; p2.font.size = Pt(10); p2.font.color.rgb = C_TEXT_MUTED

    add_footer(s12, 12)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 13: ĐÁNH GIÁ ĐỘ CHÍNH XÁC (ACCURACY & METRICS EVALUATION)
    # ══════════════════════════════════════════════════════════════════════════
    s13 = prs.slides.add_slide(blank_layout)
    add_background(s13)
    add_header(s13, "Chương 5: Đánh giá độ chính xác (Trọng tâm)", "Đánh Giá Thực Nghiệm: Ma Trận Nhầm Lẫn & Các Chỉ Số Đo Lường")

    # Left: Confusion Matrix Image
    cm_img = os.path.join(img_dir, "confusion_matrix.png")
    if os.path.exists(cm_img):
        s13.shapes.add_picture(cm_img, Inches(0.8), Inches(1.6), width=Inches(5.4))

    # Right: Formula & Metrics Card
    add_card(s13, Inches(6.5), Inches(1.6), Inches(6.033), Inches(5.0))
    tb = s13.shapes.add_textbox(Inches(6.7), Inches(1.75), Inches(5.633), Inches(4.7))
    tf = tb.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "CÁC CHỈ SỐ ĐỘ CHÍNH XÁC ĐẠT ĐƯỢC:"; p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = C_CYAN

    calc_metrics = [
        ("Precision (Độ chính xác):", "96.08%", "TP / (TP + FP) = 49 / 51 — Cực kỳ tin cậy, triệt tiêu báo động giả."),
        ("Recall (Độ thu hồi / Độ phủ):", "98.00%", "TP / (TP + FN) = 49 / 50 — Bắt trọn 49/50 kịch bản lỗi nghiêm trọng."),
        ("F1-Score (Trung bình điều hòa):", "97.03%", "2*(P*R)/(P+R) = 97.03% — Cân bằng hoàn hảo giữa độ chính xác & độ phủ."),
        ("Accuracy (Độ chính xác toàn phần):", "97.00%", "(TP + TN) / Tổng = 97/100 quyết định phân loại đúng đắn."),
        ("False Positive Rate (Báo động giả):", "4.00%", "Chỉ có 2/50 mã an toàn bị cảnh báo sai (giảm hơn 88% so với SAST).")
    ]
    for c_title, c_val, c_note in calc_metrics:
        p1 = tf.add_paragraph()
        p1.text = f"{c_title}  {c_val}"
        p1.font.size = Pt(11.5); p1.font.bold = True; p1.font.color.rgb = C_GREEN
        p2 = tf.add_paragraph()
        p2.text = c_note
        p2.font.size = Pt(9.5); p2.font.color.rgb = C_TEXT_MUTED

    add_footer(s13, 13)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 14: ĐỐI SÁNH HIỆU QUẢ CÁC PHƯƠNG PHÁP (COMPARISON)
    # ══════════════════════════════════════════════════════════════════════════
    s14 = prs.slides.add_slide(blank_layout)
    add_background(s14)
    add_header(s14, "Chương 5: Đánh giá độ chính xác (Trọng tâm)", "Đối Sánh Hiệu Quả: SAST Truyền Thống vs Single-Agent vs Multi-Agent")

    # Left: Comparison Bar Chart
    eval_img = os.path.join(img_dir, "evaluation_metrics_chart.png")
    if os.path.exists(eval_img):
        s14.shapes.add_picture(eval_img, Inches(0.8), Inches(1.6), width=Inches(6.8))

    # Right: Summary Comparison Table Card
    add_card(s14, Inches(7.8), Inches(1.6), Inches(4.733), Inches(5.0))
    tb = s14.shapes.add_textbox(Inches(8.0), Inches(1.8), Inches(4.333), Inches(4.6))
    tf = tb.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = "KẾT LUẬN THỰC NGHIỆM:"; p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = C_GREEN

    conclusions = [
        ("🏆 F1-Score Vượt Trội (97.0%):", "Hệ thống đề xuất vượt xa công cụ SAST cổ điển (51.4%) và Single-Agent AI (71.6%)."),
        ("🛡️ Triệt Tiêu Cảnh Báo Giả:", "Nhờ có Agent 3 chạy Sandbox Pytest, số ca cảnh báo giả giảm từ 31 mẫu (SAST) và 17 mẫu (Single-Agent) xuống chỉ còn 2 mẫu."),
        ("⚡ Bắt Trúng 100% Lỗi Logic:", "SAST truyền thống hoàn toàn bỏ lọt các lỗi logic (Recall 0%), trong khi Multi-Agent bắt trúng toàn bộ lỗi chia cho 0 và điều kiện biên.")
    ]
    for c_t, c_d in conclusions:
        p1 = tf.add_paragraph(); p1.text = c_t; p1.font.size = Pt(11); p1.font.bold = True; p1.font.color.rgb = C_AMBER
        p2 = tf.add_paragraph(); p2.text = c_d; p2.font.size = Pt(10.5); p2.font.color.rgb = C_TEXT_WHITE

    add_footer(s14, 14)

    # ══════════════════════════════════════════════════════════════════════════
    # SLIDE 15: KẾT LUẬN & HƯỚNG PHÁT TRIỂN (CONCLUSION & FUTURE WORK)
    # ══════════════════════════════════════════════════════════════════════════
    s15 = prs.slides.add_slide(blank_layout)
    add_background(s15)
    add_header(s15, "Chương 6: Kết luận & Hướng phát triển", "Tổng Kết Đề Tài & Lời Cảm Ơn Hội Đồng Chấm Thi")

    # Left Card: Achievements
    add_card(s15, Inches(0.8), Inches(1.6), Inches(5.7), Inches(4.2))
    tb1 = s15.shapes.add_textbox(Inches(1.0), Inches(1.8), Inches(5.3), Inches(3.8))
    tf1 = tb1.text_frame; tf1.word_wrap = True
    p = tf1.paragraphs[0]; p.text = "🎯 CÁC KẾT QUẢ ĐẠT ĐƯỢC:"; p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = C_CYAN
    achievements = [
        "1. Xây dựng hoàn chỉnh hệ thống Multi-Agent DevSecOps với 3 Agent chuyên biệt và cơ chế tranh luận 5 vòng có trọng số.",
        "2. Tích hợp thực thi Sandbox Pytest cách ly giúp triệt tiêu cảnh báo giả (False Positives < 4%).",
        "3. Tối ưu hóa hàng đợi AsyncPRQueue phản hồi Webhook tức thì (<15ms), không bị timeout khi tải cao.",
        "4. Xây dựng Dashboard Dark Mode 4 màn hình trực quan và tích hợp trợ lý hỏi đáp trực tiếp Gemini AI.",
        "5. Đánh giá thực nghiệm đạt F1-Score 97.0%, xuất sắc hoàn thành 100% mục tiêu đồ án."
    ]
    for ach in achievements:
        pa = tf1.add_paragraph(); pa.text = ach; pa.font.size = Pt(10.5); pa.font.color.rgb = C_TEXT_WHITE

    # Right Card: Future Work
    add_card(s15, Inches(6.833), Inches(1.6), Inches(5.7), Inches(4.2))
    tb2 = s15.shapes.add_textbox(Inches(7.033), Inches(1.8), Inches(5.3), Inches(3.8))
    tf2 = tb2.text_frame; tf2.word_wrap = True
    p = tf2.paragraphs[0]; p.text = "🚀 HƯỚNG PHÁT TRIỂN TIẾP THEO:"; p.font.size = Pt(13); p.font.bold = True; p.font.color.rgb = C_AMBER
    futures = [
        "• Hỗ trợ Local LLM On-Premise: Tích hợp LLaMA 3 / DeepSeek-Coder qua vLLM giúp doanh nghiệp bảo mật mã nguồn nội bộ.",
        "• Tự động sửa lỗi (Auto-Fix PR): Agent không chỉ comment mà tự tạo commit sửa code an toàn trên nhánh mới.",
        "• Mở rộng đa ngôn ngữ: Cấu hình Sandbox Docker Container hỗ trợ Java, C#, Golang, Rust, Node.js.",
        "• Đóng gói thành GitHub App / GitLab Extension trên Marketplace toàn cầu."
    ]
    for fu in futures:
        pf = tf2.add_paragraph(); pf.text = fu; pf.font.size = Pt(10.5); pf.font.color.rgb = C_TEXT_WHITE

    # Bottom Thanks Banner
    add_card(s15, Inches(0.8), Inches(6.0), Inches(11.733), Inches(0.8), bg_color=RGBColor(15, 23, 42), border_color=C_GREEN)
    tb_th = s15.shapes.add_textbox(Inches(1.0), Inches(6.05), Inches(11.333), Inches(0.7))
    tf_th = tb_th.text_frame
    p_th = tf_th.paragraphs[0]
    p_th.text = "EM XIN TRÂN TRỌNG CẢM ƠN QUÝ THẦY CÔ TRONG HỘI ĐỒNG ĐÃ LẮNG NGHE!"
    p_th.font.size = Pt(15); p_th.font.bold = True; p_th.font.color.rgb = C_GREEN
    p_th.alignment = PP_ALIGN.CENTER

    add_footer(s15, 15)

    # Save PPTX
    out_pptx = r"d:\phát triển ứng dụng\devsecops-multiagent\Bao_Cao_Thuyet_Trinh_DevSecOps_MultiAgent_DHLacHong.pptx"
    prs.save(out_pptx)
    print(f"✅ Đã tạo thành công PowerPoint 15 Slides tại: {out_pptx}")

if __name__ == "__main__":
    build_presentation()
