"""
Mock Data - Dữ liệu giả lập Pull Request để test
Không cần kết nối GitHub thật khi MOCK_MODE=true
"""

MOCK_PULL_REQUEST = {
    "number": 42,
    "title": "feat: Thêm hệ thống xác thực người dùng",
    "url": "https://github.com/example/myapp/pull/42",
    "repo": "example/myapp",
    "author": "developer_nguyen",
    "base_branch": "main",
    "head_branch": "feature/user-auth",
}

# Code diff giả lập - chứa nhiều lỗi cố ý để test các agent
MOCK_CODE_DIFF = """
diff --git a/app/auth/login.py b/app/auth/login.py
new file mode 100644
--- /dev/null
+++ b/app/auth/login.py
@@ -0,0 +1,85 @@
+import sqlite3
+import hashlib
+import os
+
+# Kết nối database
+DB_SECRET_KEY = "admin123"  # Hardcoded password
+DATABASE_URL = "sqlite:///users.db"
+
+def login_user(username, password):
+    \"\"\"Xác thực người dùng\"\"\"
+    conn = sqlite3.connect("users.db")
+    cursor = conn.cursor()
+    
+    # SQL Injection vulnerability!
+    query = f"SELECT * FROM users WHERE username='{username}' AND password='{password}'"
+    cursor.execute(query)
+    user = cursor.fetchone()
+    
+    if user:
+        return {"status": "success", "user": user}
+    return {"status": "failed"}
+
+def register_user(username, password, email):
+    \"\"\"Đăng ký người dùng mới\"\"\"
+    conn = sqlite3.connect("users.db")
+    cursor = conn.cursor()
+    
+    # Lưu mật khẩu dạng plain text - KHÔNG an toàn!
+    cursor.execute("INSERT INTO users VALUES (?, ?, ?)", (username, password, email))
+    conn.commit()
+    return True
+
+def get_user_profile(user_id):
+    \"\"\"Lấy thông tin user\"\"\"
+    conn = sqlite3.connect("users.db")
+    cursor = conn.cursor()
+    
+    # SQL Injection thứ 2
+    cursor.execute(f"SELECT * FROM users WHERE id={user_id}")
+    return cursor.fetchone()

diff --git a/app/templates/profile.html b/app/templates/profile.html  
new file mode 100644
--- /dev/null
+++ b/app/templates/profile.html
@@ -0,0 +1,20 @@
+<!DOCTYPE html>
+<html>
+<body>
+    <h1>Trang cá nhân</h1>
+    
+    <!-- XSS vulnerability - hiển thị user input trực tiếp -->
+    <div id="username-display"></div>
+    <script>
+        var username = location.hash.slice(1);
+        // XSS: không sanitize input từ URL hash
+        document.getElementById('username-display').innerHTML = username;
+        
+        // Insecure: lưu token vào localStorage
+        localStorage.setItem('auth_token', 'eyJ0eXAiOiJKV1Q...');
+    </script>
+    
+    <!-- CSRF: form không có CSRF token -->
+    <form action="/delete-account" method="POST">
+        <button>Xóa tài khoản</button>
+    </form>
+</body>
+</html>

diff --git a/app/utils/calculator.py b/app/utils/calculator.py
new file mode 100644
--- /dev/null
+++ b/app/utils/calculator.py
@@ -0,0 +1,30 @@
+def divide(a, b):
+    \"\"\"Chia hai số\"\"\"
+    # Logic error: không kiểm tra chia cho 0!
+    return a / b
+
+def calculate_discount(price, discount_percent):
+    \"\"\"Tính giá sau khuyến mãi\"\"\"
+    # Logic error: không validate input âm
+    discounted = price - (price * discount_percent / 100)
+    return discounted
+
+def process_items(items):
+    \"\"\"Xử lý danh sách items\"\"\"
+    results = []
+    # Logic error: không handle trường hợp items là None
+    for item in items:
+        if item['active'] == True:
+            results.append(item['name'].upper())
+    return results
"""

# Các files bị thay đổi trong PR
MOCK_FILES_CHANGED = [
    {
        "filename": "app/auth/login.py",
        "status": "added",
        "additions": 35,
        "deletions": 0,
        "patch": MOCK_CODE_DIFF
    },
    {
        "filename": "app/templates/profile.html",
        "status": "added",
        "additions": 20,
        "deletions": 0,
        "patch": MOCK_CODE_DIFF
    },
    {
        "filename": "app/utils/calculator.py",
        "status": "added",
        "additions": 30,
        "deletions": 0,
        "patch": MOCK_CODE_DIFF
    }
]
