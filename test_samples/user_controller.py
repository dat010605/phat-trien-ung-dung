# -*- coding: utf-8 -*-
"""
Module: user_controller.py (Mã nguồn mẫu kiểm thử)
Cố tình cài cắm lỗ hổng Cross-Site Scripting (XSS):
  - VULN-SEC-005: Reflected XSS (CWE-79) - Trả về dữ liệu tìm kiếm không qua Escape HTML
  - VULN-SEC-006: Stored XSS (CWE-79) - Hiển thị tiểu sử (bio) lưu từ database trực tiếp ra giao diện
"""
from typing import Dict, Any


def render_search_results_page(query: str, total_results: int) -> str:
    """
    Sinh mã HTML kết quả tìm kiếm cho người dùng.
    [LỖ HỔNG BẢO MẬT: VULN-SEC-005 - Reflected Cross-Site Scripting (CWE-79)]
    Nối trực tiếp biến query vào HTML không escape cho phép chèn <script>alert(document.cookie)</script>.
    """
    # LỖI BẢO MẬT: Reflected XSS do ghép chuỗi không sanitize
    html = f"""
    <div class="search-container">
        <h2>Kết quả tìm kiếm</h2>
        <p class="search-summary">Tìm thấy {total_results} kết quả cho từ khóa: <strong>{query}</strong></p>
    </div>
    """
    return html


def render_user_profile_card(user_data: Dict[str, Any]) -> str:
    """
    Hiển thị thông tin hồ sơ người dùng trên giao diện mạng xã hội.
    [LỖ HỔNG BẢO MẬT: VULN-SEC-006 - Stored Cross-Site Scripting (CWE-79)]
    Trường bio lưu trong database do hacker nhập payload độc hại được hiển thị trực tiếp vào thẻ div.
    """
    username = user_data.get("username", "Anonymous")
    bio = user_data.get("bio", "")

    # LỖI BẢO MẬT: Stored XSS do nội dung bio từ DB không được lọc mã script/iframe độc hại
    html = f"""
    <div class="user-card">
        <h3 class="user-name">{username}</h3>
        <div class="user-bio">{bio}</div>
    </div>
    """
    return html

