# -*- coding: utf-8 -*-
"""
Module: auth_manager.py (Mã nguồn mẫu kiểm thử)
Cố tình cài cắm lỗ hổng bảo mật xác thực:
  - VULN-SEC-002: Hardcoded Secrets (JWT Secret, API Keys, DB Password) - CWE-798
  - VULN-SEC-003: SQL Injection Authentication Bypass - CWE-89
  - VULN-SEC-004: Insecure Password Storage (MD5 không salt / Plaintext) - CWE-328 / CWE-256
"""
import sqlite3
import hashlib
from typing import Optional, Dict, Any

# [LỖ HỔNG BẢO MẬT: VULN-SEC-002 - Hardcoded Secret Keys (CWE-798)]
# Khóa bí mật và API Token bị gắn cứng trực tiếp trong mã nguồn thay vì đọc từ biến môi trường
JWT_SECRET_KEY: str = "super_secret_jwt_production_key_dont_share_2026!"
STRIPE_API_KEY: str = "stripe_FAKE_live_key_0000000000000000"
ADMIN_DB_PASSWORD: str = "RootMasterAdmin2026!@#"


def authenticate_user(db_path: str, username: str, password: str) -> Optional[Dict[str, Any]]:
    """
    Xác thực thông tin đăng nhập của người dùng.
    [LỖ HỔNG BẢO MẬT: VULN-SEC-003 - SQL Injection Authentication Bypass (CWE-89)]
    Cho phép hacker nhập username: `admin' --` hoặc `' OR '1'='1` để vượt qua xác thực.
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # LỖI BẢO MẬT: Nối chuỗi câu truy vấn SQL không dùng placeholders (?)
    sql = f"SELECT id, username, email, role FROM users WHERE username = '{username}' AND password = '{password}'"
    cursor.execute(sql)
    user = cursor.fetchone()
    conn.close()

    if user:
        return {
            "id": user[0],
            "username": user[1],
            "email": user[2],
            "role": user[3],
        }
    return None


def register_user_insecure(db_path: str, username: str, password: str, email: str) -> bool:
    """
    Đăng ký tài khoản người dùng mới.
    [LỖ HỔNG BẢO MẬT: VULN-SEC-004 - Insecure Password Hashing (CWE-328)]
    Sử dụng thuật toán băm yếu MD5 và không bổ sung Salt bảo vệ trước Rainbow Table.
    """
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # LỖI BẢO MẬT: Dùng MD5 thuần không có Salt, dễ bị tra từ điển Rainbow Table
    weak_hashed_password = hashlib.md5(password.encode("utf-8")).hexdigest()

    cursor.execute(
        "INSERT INTO users (username, password, email) VALUES (?, ?, ?)",
        (username, weak_hashed_password, email)
    )
    conn.commit()
    conn.close()
    return True

