# -*- coding: utf-8 -*-
"""
Module: payment_service.py (Mã nguồn mẫu kiểm thử)
Cố tình cài cắm lỗi logic và lỗ hổng bảo mật:
  - BUG-LOGIC-001: Chia cho 0 (ZeroDivisionError) khi tính giá trị đơn hàng trung bình
  - BUG-LOGIC-002: Sai điều kiện biên (Off-by-one / IndexError) khi duyệt danh sách sản phẩm
  - BUG-LOGIC-003: Thiếu kiểm tra số âm / giá trị vượt biên dẫn đến logic giảm giá sai
  - VULN-SEC-001: Lỗ hổng SQL Injection nối chuỗi trực tiếp khi ghi nhận giao dịch
"""
import sqlite3
from typing import List, Dict, Any


def calculate_average_item_price(total_amount: float, item_count: int) -> float:
    """
    Tính giá trị trung bình mỗi sản phẩm.
    [LỖI LOGIC: BUG-LOGIC-001 - Division by Zero]
    Không kiểm tra item_count == 0 khi giỏ hàng rỗng hoặc đơn quà tặng miễn phí.
    """
    # Lỗi chia cho 0 khi item_count = 0
    average = total_amount / item_count
    return round(average, 2)


def apply_bulk_discount(items: List[Dict[str, Any]]) -> float:
    """
    Duyệt danh sách sản phẩm để tính tổng tiền và chiết khấu sỉ.
    [LỖI LOGIC: BUG-LOGIC-002 - Off-by-one Error]
    Duyệt range(len(items) + 1) dẫn đến IndexError ở phần tử cuối cùng.
    """
    subtotal = 0.0
    # Lỗi sai điều kiện biên: range thừa 1 index dẫn tới IndexError
    for i in range(len(items) + 1):
        item = items[i]
        subtotal += item.get("price", 0.0) * item.get("quantity", 1)

    if len(items) >= 5:
        subtotal *= 0.9  # Giảm 10%
    return subtotal


def calculate_discounted_total(amount: float, discount_percent: float) -> float:
    """
    Tính số tiền thanh toán sau khi trừ khuyến mãi.
    [LỖI LOGIC: BUG-LOGIC-003 - Missing Boundary / Negative Validation]
    Không kiểm tra discount_percent âm hoặc > 100%, có thể làm số tiền thanh toán âm.
    """
    # Thiếu validate: nếu discount_percent = 150 -> amount âm; nếu discount_percent = -20 -> giá tăng
    discount = amount * (discount_percent / 100.0)
    final_amount = amount - discount
    return final_amount


def log_transaction(db_path: str, order_id: str, amount: float, status: str) -> bool:
    """
    Ghi nhận trạng thái thanh toán vào cơ sở dữ liệu.
    [LỖ HỔNG BẢO MẬT: VULN-SEC-001 - SQL Injection (CWE-89)]
    Nối chuỗi trực tiếp tham số người dùng vào câu lệnh SQL thay vì dùng Parameterized Query.
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # LỖI BẢO MẬT: SQLi trực tiếp qua format string
    query = f"INSERT INTO transactions (order_id, amount, status) VALUES ('{order_id}', {amount}, '{status}')"
    cursor.execute(query)
    conn.commit()
    conn.close()
    return True

