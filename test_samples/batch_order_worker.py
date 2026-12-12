# -*- coding: utf-8 -*-
"""
Module: batch_order_worker.py (Mã nguồn mẫu kiểm thử)
Cố tình cài cắm lỗi logic vòng lặp và điều kiện biên:
  - BUG-LOGIC-004: Vòng lặp vô tận (Infinite Loop - CWE-835) khi xử lý hàng đợi retry đơn hàng
  - BUG-LOGIC-005: Sai điều kiện biên (Boundary Condition - CWE-193) khi phân tách lô đơn hàng
"""
import time
from typing import List, Dict, Any


def process_failed_order_retries(retry_queue: List[Dict[str, Any]], max_attempts: int = 3) -> Dict[str, int]:
    """
    Xử lý các đơn hàng bị thất bại cần gửi lại.
    [LỖI LOGIC: BUG-LOGIC-004 - Infinite While Loop (CWE-835)]
    Khi đơn hàng gặp lỗi mạng tạm thời, logic xử lý quên pop khỏi queue hoặc không cập nhật
    biến đếm retry_count, dẫn đến vòng while chạy mãi mãi làm treo tiến trình (100% CPU).
    """
    processed_count = 0
    failed_count = 0

    # LỖI LOGIC: Không pop đơn hàng hoặc không tăng attempt trong nhánh ngoại lệ
    index = 0
    while index < len(retry_queue):
        order = retry_queue[index]
        status = order.get("status")

        if status == "SUCCESS":
            processed_count += 1
            index += 1
        elif status == "FATAL_ERROR":
            failed_count += 1
            index += 1
        else:
            # Nhánh TEMPORARY_ERROR: Cố tình quên tăng index hoặc pop -> Vòng lặp vô hạn!
            pass  # LỖI: Thiếu index += 1 hoặc queue.pop() khi gặp TEMPORARY_ERROR

    return {"processed": processed_count, "failed": failed_count}


def partition_batch_orders(orders: List[Dict[str, Any]], max_batch_size: int) -> List[List[Dict[str, Any]]]:
    """
    Chia danh sách đơn hàng lớn thành các lô nhỏ (chunking).
    [LỖI LOGIC: BUG-LOGIC-005 - Boundary Off-by-one in Slicing (CWE-193)]
    Sử dụng i + max_batch_size + 1 gây thừa phần tử và trùng lặp bản ghi giữa các lô.
    """
    batches = []
    # LỖI: Bước nhảy step = max_batch_size nhưng slice lấy tới i + max_batch_size + 1
    # Dẫn đến phần tử tại biên bị trùng lặp giữa 2 batch liên tiếp!
    for i in range(0, len(orders), max_batch_size):
        chunk = orders[i : i + max_batch_size + 1]
        batches.append(chunk)

    return batches

