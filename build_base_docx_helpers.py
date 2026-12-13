# -*- coding: utf-8 -*-
"""
Script tự động khởi tạo Báo cáo Đồ án Tốt nghiệp / Báo cáo Phát triển Ứng dụng
Đại học Lạc Hồng - Khoa Công nghệ Thông tin
Đề tài: XÂY DỰNG HỆ THỐNG TỰ ĐỘNG HÓA DEVSECOPS CODE REVIEW VÀ KIỂM THỬ BẢO MẬT DỰA TRÊN KIẾN TRÚC ĐA TÁC TỬ (MULTI-AGENT AI)
Đảm bảo độ dài trên 40 trang, định dạng chuẩn mực, đầy đủ hình ảnh, bảng đặc tả và công thức đánh giá độ chính xác.
"""
import os
import sys
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_background(cell, fill_hex):
    """Đặt màu nền cho cell trong bảng"""
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def set_cell_margins(cell, top=120, bottom=120, left=150, right=150):
    """Đặt padding cho cell (đơn vị dxa: 1 pt = 20 dxa)"""
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = parse_xml(
        f'<w:tcMar {nsdecls("w")}>'
        f'<w:top w:w="{top}" w:type="dxa"/>'
        f'<w:bottom w:w="{bottom}" w:type="dxa"/>'
        f'<w:left w:w="{left}" w:type="dxa"/>'
        f'<w:right w:w="{right}" w:type="dxa"/>'
        f'</w:tcMar>'
    )
    tcPr.append(tcMar)

def set_table_borders(table, color="D3D3D3"):
    """Đặt viền thanh mảnh cho bảng"""
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)

def format_paragraph(p, space_before=0, space_after=6, line_spacing=1.3, first_indent=0, align=None):
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    if first_indent > 0:
        p.paragraph_format.first_line_indent = Cm(first_indent)
    else:
        p.paragraph_format.first_line_indent = Cm(0)

def set_run_font(run, name="Times New Roman", size_pt=13, bold=False, italic=False, color_rgb=None):
    """Đặt font chữ Times New Roman chuẩn xác cho run, bảo đảm không bị lỗi Unicode"""
    run.font.name = name
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.italic = italic
    if color_rgb is not None:
        run.font.color.rgb = color_rgb
    else:
        run.font.color.rgb = RGBColor(0, 0, 0)  # Chuẩn màu đen academic
    
    # Thiết lập rFonts XML để Word không bị đổi font khi gõ tiếng Việt
    rPr = run._r.get_or_add_rPr()
    rFonts = parse_xml(f'<w:rFonts {nsdecls("w")} w:ascii="{name}" w:hAnsi="{name}" w:cs="{name}"/>')
    rPr.append(rFonts)

def add_heading_1(doc, text):
    p = doc.add_paragraph(style='Heading 1')
    p.paragraph_format.space_before = Pt(18)
    p.paragraph_format.space_after = Pt(10)
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.keep_with_next = True
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(text)
    set_run_font(run, "Times New Roman", 15, bold=True, color_rgb=RGBColor(0, 0, 0))
    return p

def add_heading_2(doc, text):
    p = doc.add_paragraph(style='Heading 2')
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.keep_with_next = True
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(text)
    set_run_font(run, "Times New Roman", 13.5, bold=True, color_rgb=RGBColor(0, 0, 0))
    return p

def add_heading_3(doc, text):
    p = doc.add_paragraph(style='Heading 3')
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.3
    p.paragraph_format.keep_with_next = True
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(text)
    set_run_font(run, "Times New Roman", 13, bold=True, italic=True, color_rgb=RGBColor(0, 0, 0))
    return p

def add_body_p(doc, text, bold_prefix="", italic=False):
    p = doc.add_paragraph()
    format_paragraph(p, space_before=0, space_after=6, line_spacing=1.3, first_indent=1.27, align=WD_ALIGN_PARAGRAPH.JUSTIFY)
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        set_run_font(r_pre, "Times New Roman", 13, bold=True, italic=False, color_rgb=RGBColor(0, 0, 0))
    run = p.add_run(text)
    set_run_font(run, "Times New Roman", 13, bold=False, italic=italic, color_rgb=RGBColor(0, 0, 0))
    return p

def add_bullet_p(doc, text, bold_prefix=""):
    p = doc.add_paragraph(style='List Bullet')
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.left_indent = Cm(1.5)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if bold_prefix:
        r_pre = p.add_run(bold_prefix)
        set_run_font(r_pre, "Times New Roman", 13, bold=True, color_rgb=RGBColor(0, 0, 0))
    run = p.add_run(text)
    set_run_font(run, "Times New Roman", 13, bold=False, color_rgb=RGBColor(0, 0, 0))
    return p

def add_table_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)
    run.font.bold = True
    run.font.color.rgb = RGBColor(30, 41, 59)
    return p

def add_figure_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(12)
    run = p.add_run(text)
    run.font.name = "Times New Roman"
    run.font.size = Pt(11.5)
    run.font.bold = True
    run.font.italic = True
    run.font.color.rgb = RGBColor(71, 85, 105)
    return p

def add_image_safe(doc, img_path, caption_text, width=Inches(6.0)):
    if os.path.exists(img_path):
        p_img = doc.add_paragraph()
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(8)
        p_img.paragraph_format.space_after = Pt(2)
        run_img = p_img.add_run()
        run_img.add_picture(img_path, width=width)
        add_figure_caption(doc, caption_text)
    else:
        add_body_p(doc, f"[{caption_text} - File ảnh: {os.path.basename(img_path)}]")

def add_usecase_spec_table(doc, uc_name, context, desc, actors, trigger, result, flow_rows, exceptions="Không."):
    """Tạo bảng đặc tả UseCase theo đúng chuẩn template của ĐH Lạc Hồng"""
    add_table_caption(doc, f"Bảng đặc tả: {uc_name}")
    table = doc.add_table(rows=7 + len(flow_rows), cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)

    headers = [
        ("Usecase", uc_name),
        ("Ngữ cảnh", context),
        ("Mô tả", desc),
        ("Tác Nhân", actors),
        ("Sự kiện kích hoạt", trigger),
        ("Kết quả mong đợi", result)
    ]
    for idx, (label, val) in enumerate(headers):
        c0 = table.cell(idx, 0)
        c0.text = label
        set_cell_background(c0, "F1F5F9")
        set_cell_margins(c0)
        c0.paragraphs[0].runs[0].font.name = "Times New Roman"
        c0.paragraphs[0].runs[0].font.size = Pt(11.5)
        c0.paragraphs[0].runs[0].font.bold = True

        c1 = table.cell(idx, 1)
        c2 = table.cell(idx, 2)
        c1.merge(c2)
        c1.text = val
        set_cell_margins(c1)
        c1.paragraphs[0].runs[0].font.name = "Times New Roman"
        c1.paragraphs[0].runs[0].font.size = Pt(11.5)

    # Row Luồng sự kiện
    row_flow_header = 6
    c_flow_lbl = table.cell(row_flow_header, 0)
    c_flow_lbl.text = "Luồng sự kiện"
    set_cell_background(c_flow_lbl, "F1F5F9")
    set_cell_margins(c_flow_lbl)
    c_flow_lbl.paragraphs[0].runs[0].font.name = "Times New Roman"
    c_flow_lbl.paragraphs[0].runs[0].font.size = Pt(11.5)
    c_flow_lbl.paragraphs[0].runs[0].font.bold = True

    c_act = table.cell(row_flow_header, 1)
    c_act.text = "Actor (Người dùng / Git Webhook)"
    set_cell_background(c_act, "E2E8F0")
    set_cell_margins(c_act)
    c_act.paragraphs[0].runs[0].font.name = "Times New Roman"
    c_act.paragraphs[0].runs[0].font.size = Pt(11)
    c_act.paragraphs[0].runs[0].font.bold = True

    c_sys = table.cell(row_flow_header, 2)
    c_sys.text = "System (Hệ thống Multi-Agent DevSecOps)"
    set_cell_background(c_sys, "E2E8F0")
    set_cell_margins(c_sys)
    c_sys.paragraphs[0].runs[0].font.name = "Times New Roman"
    c_sys.paragraphs[0].runs[0].font.size = Pt(11)
    c_sys.paragraphs[0].runs[0].font.bold = True

    for f_idx, (act_text, sys_text) in enumerate(flow_rows):
        r_curr = row_flow_header + 1 + f_idx
        c_space = table.cell(r_curr, 0)
        c_space.text = f"Bước {f_idx+1}"
        set_cell_background(c_space, "F8FAFC")
        set_cell_margins(c_space)
        c_space.paragraphs[0].runs[0].font.name = "Times New Roman"
        c_space.paragraphs[0].runs[0].font.size = Pt(10.5)

        c_a = table.cell(r_curr, 1)
        c_a.text = act_text
        set_cell_margins(c_a)
        c_a.paragraphs[0].runs[0].font.name = "Times New Roman"
        c_a.paragraphs[0].runs[0].font.size = Pt(11)

        c_s = table.cell(r_curr, 2)
        c_s.text = sys_text
        set_cell_margins(c_s)
        c_s.paragraphs[0].runs[0].font.name = "Times New Roman"
        c_s.paragraphs[0].runs[0].font.size = Pt(11)

    # Ngoại lệ
    row_ex = table.add_row()
    c_ex_lbl = row_ex.cells[0]
    c_ex_lbl.text = "Ngoại lệ"
    set_cell_background(c_ex_lbl, "F1F5F9")
    set_cell_margins(c_ex_lbl)
    c_ex_lbl.paragraphs[0].runs[0].font.name = "Times New Roman"
    c_ex_lbl.paragraphs[0].runs[0].font.size = Pt(11.5)
    c_ex_lbl.paragraphs[0].runs[0].font.bold = True

    c_ex_val = row_ex.cells[1]
    c_ex_val.merge(row_ex.cells[2])
    c_ex_val.text = exceptions
    set_cell_margins(c_ex_val)
    c_ex_val.paragraphs[0].runs[0].font.name = "Times New Roman"
    c_ex_val.paragraphs[0].runs[0].font.size = Pt(11)

    p_spacer = doc.add_paragraph()
    p_spacer.paragraph_format.space_before = Pt(4)
    p_spacer.paragraph_format.space_after = Pt(4)

def add_bookmark(paragraph, bm_name, bm_id):
    """Gắn bookmark XML vào một paragraph đúng chuẩn OOXML (sau pPr) để làm đích cho PAGEREF và Hyperlink"""
    bm_start = parse_xml(f'<w:bookmarkStart {nsdecls("w")} w:id="{bm_id}" w:name="{bm_name}"/>')
    bm_end = parse_xml(f'<w:bookmarkEnd {nsdecls("w")} w:id="{bm_id}"/>')
    pPr = paragraph._p.find(qn('w:pPr'))
    if pPr is not None:
        idx = list(paragraph._p).index(pPr) + 1
        paragraph._p.insert(idx, bm_start)
    else:
        paragraph._p.insert(0, bm_start)
    paragraph._p.append(bm_end)

def add_pageref_field(paragraph, bm_name, fallback_text, font_name="Times New Roman", size_pt=13):
    """Chèn field PAGEREF tự động cập nhật số trang và hỗ trợ Ctrl+Click"""
    r_begin = paragraph.add_run()
    r_begin._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>'))

    r_instr = paragraph.add_run()
    r_instr._r.append(parse_xml(f'<w:instrText {nsdecls("w")} xml:space="preserve"> PAGEREF {bm_name} \\h </w:instrText>'))

    r_sep = paragraph.add_run()
    r_sep._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>'))

    r_val = paragraph.add_run(str(fallback_text))
    set_run_font(r_val, font_name, size_pt, bold=False, color_rgb=RGBColor(0, 0, 0))

    r_end = paragraph.add_run()
    r_end._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))

def enable_auto_update_fields(doc):
    """Bật tự động cập nhật toàn bộ trường số trang (Fields) khi mở file trong Word"""
    settings = doc.settings.element
    if settings.find(qn('w:updateFields')) is None:
        settings.append(parse_xml(f'<w:updateFields {nsdecls("w")} w:val="true"/>'))

print("Base setup module ready!")
