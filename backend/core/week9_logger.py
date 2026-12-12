"""
Week 9 Logger — Chuyên ghi log cho GitHub/GitLab API và Database operations
──────────────────────────────────────────────────────────────────────────────
Output:
  - Terminal: ANSI màu sắc, log timestamp chi tiết
  - File:     logs/week9_git_comment_and_db.log

Log mọi:
  - HTTP Request/Response khi gọi GitHub/GitLab API
  - Insert/Update/Select database
  - Kết quả post comment lên Pull Request
"""
import logging
import os
import sys
import json
from datetime import datetime
from pathlib import Path


# ─────────────────────────────────────────────
#  ANSI Color Codes
# ─────────────────────────────────────────────
class C:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"

    CYAN    = "\033[36m"
    GREEN   = "\033[32m"
    YELLOW  = "\033[33m"
    RED     = "\033[31m"
    MAGENTA = "\033[35m"
    BLUE    = "\033[34m"
    WHITE   = "\033[37m"

    BRIGHT_CYAN    = "\033[96m"
    BRIGHT_GREEN   = "\033[92m"
    BRIGHT_YELLOW  = "\033[93m"
    BRIGHT_RED     = "\033[91m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_BLUE    = "\033[94m"
    BRIGHT_WHITE   = "\033[97m"

    BG_GREEN  = "\033[42m"
    BG_RED    = "\033[41m"
    BG_BLUE   = "\033[44m"
    BG_YELLOW = "\033[43m"


# ─────────────────────────────────────────────
#  Custom Levels
# ─────────────────────────────────────────────
GIT_REQUEST_LEVEL  = 21
GIT_RESPONSE_LEVEL = 22
DB_WRITE_LEVEL     = 23
DB_READ_LEVEL      = 24
SECTION9_LEVEL     = 35
SUCCESS9_LEVEL     = 25

logging.addLevelName(GIT_REQUEST_LEVEL,  "GIT_REQ")
logging.addLevelName(GIT_RESPONSE_LEVEL, "GIT_RES")
logging.addLevelName(DB_WRITE_LEVEL,     "DB_WRITE")
logging.addLevelName(DB_READ_LEVEL,      "DB_READ")
logging.addLevelName(SECTION9_LEVEL,     "SECTION9")
logging.addLevelName(SUCCESS9_LEVEL,     "SUCCESS9")

LEVEL_COLORS = {
    "DEBUG":    C.DIM + C.WHITE,
    "INFO":     C.BRIGHT_BLUE,
    "SUCCESS9": C.BRIGHT_GREEN,
    "WARNING":  C.BRIGHT_YELLOW,
    "ERROR":    C.BRIGHT_RED,
    "CRITICAL": C.BOLD + C.BG_RED + C.WHITE,
    "SECTION9": C.BOLD + C.BRIGHT_CYAN,
    "GIT_REQ":  C.BOLD + C.BRIGHT_MAGENTA,
    "GIT_RES":  C.BRIGHT_GREEN,
    "DB_WRITE": C.BOLD + C.BRIGHT_YELLOW,
    "DB_READ":  C.BRIGHT_CYAN,
}

LEVEL_ICONS = {
    "DEBUG":    "🔧",
    "INFO":     "ℹ️ ",
    "SUCCESS9": "✅",
    "WARNING":  "⚠️ ",
    "ERROR":    "❌",
    "CRITICAL": "💥",
    "SECTION9": "══",
    "GIT_REQ":  "📤",
    "GIT_RES":  "📥",
    "DB_WRITE": "💾",
    "DB_READ":  "🔍",
}


class Week9ColoredFormatter(logging.Formatter):
    def format(self, record):
        level  = record.levelname
        color  = LEVEL_COLORS.get(level, C.WHITE)
        icon   = LEVEL_ICONS.get(level, "  ")
        ts     = datetime.fromtimestamp(record.created).strftime("%H:%M:%S.%f")[:-3]
        ts_str = f"{C.DIM}{ts}{C.RESET}"
        badge  = f"{color}{C.BOLD}[{level:<8}]{C.RESET}"
        msg    = record.getMessage()
        return f"{ts_str} {badge} {icon} {color}{msg}{C.RESET}"


class Week9PlainFormatter(logging.Formatter):
    def format(self, record):
        ts  = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        lvl = record.levelname
        msg = record.getMessage()
        return f"[{ts}] [{lvl:<8}] {msg}"


class Week9Logger:
    """Logger chuyên dụng Tuần 9 — Git API + DB operations."""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        log_dir = Path(__file__).parent.parent.parent / "logs"
        log_dir.mkdir(exist_ok=True)
        self.log_file = log_dir / "week9_git_comment_and_db.log"

        self.logger = logging.getLogger("week9")
        self.logger.setLevel(logging.DEBUG)
        self.logger.handlers.clear()

        # Enable ANSI on Windows
        if sys.platform == "win32":
            try:
                import ctypes
                ctypes.windll.kernel32.SetConsoleMode(
                    ctypes.windll.kernel32.GetStdHandle(-11), 7
                )
            except Exception:
                pass

        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(logging.DEBUG)
        ch.setFormatter(Week9ColoredFormatter())

        fh = logging.FileHandler(self.log_file, encoding="utf-8", mode="a")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(Week9PlainFormatter())

        self.logger.addHandler(ch)
        self.logger.addHandler(fh)

    # ── Base levels ──
    def debug(self, msg):    self.logger.debug(msg)
    def info(self, msg):     self.logger.info(msg)
    def warning(self, msg):  self.logger.warning(msg)
    def error(self, msg):    self.logger.error(msg)
    def critical(self, msg): self.logger.critical(msg)

    def success(self, msg):
        self.logger.log(SUCCESS9_LEVEL, msg)

    def section(self, title: str, width: int = 68):
        border = "═" * width
        self.logger.log(SECTION9_LEVEL, border)
        self.logger.log(SECTION9_LEVEL, f"  {title.center(width - 4)}")
        self.logger.log(SECTION9_LEVEL, border)

    def separator(self, char="─", width=68):
        self.logger.log(SECTION9_LEVEL, char * width)

    # ── Git API logs ──
    def git_request(self, method: str, url: str, headers: dict = None, body: str = None):
        """Log HTTP request đến Git API."""
        self.logger.log(GIT_REQUEST_LEVEL,
                        f"→ {method.upper()} {url}")
        if headers:
            safe_headers = {k: ("***" if "token" in k.lower() or "auth" in k.lower()
                                else v) for k, v in headers.items()}
            self.logger.log(GIT_REQUEST_LEVEL,
                            f"  Headers: {json.dumps(safe_headers, ensure_ascii=False)[:200]}")
        if body:
            self.logger.log(GIT_REQUEST_LEVEL,
                            f"  Body preview: {str(body)[:150]}...")

    def git_response(self, status_code: int, url: str, body: any = None, elapsed_ms: float = 0):
        """Log HTTP response từ Git API."""
        ok = "✅" if 200 <= status_code < 300 else "❌"
        self.logger.log(GIT_RESPONSE_LEVEL,
                        f"← {ok} HTTP {status_code} | {url} | {elapsed_ms:.0f}ms")
        if body and status_code >= 400:
            self.logger.log(GIT_RESPONSE_LEVEL,
                            f"  Error body: {str(body)[:300]}")
        elif body and isinstance(body, dict):
            if "html_url" in body:
                self.logger.log(GIT_RESPONSE_LEVEL,
                                f"  Comment URL: {body['html_url']}")
            if "id" in body:
                self.logger.log(GIT_RESPONSE_LEVEL,
                                f"  Comment ID: {body['id']}")

    # ── Database logs ──
    def db_write(self, table: str, operation: str, record_id: any = None, details: str = ""):
        """Log database write operation."""
        rid = f" [ID={record_id}]" if record_id else ""
        self.logger.log(DB_WRITE_LEVEL,
                        f"DB {operation.upper()} → {table}{rid} {details}")

    def db_read(self, table: str, filters: str = "", count: int = None):
        """Log database read operation."""
        cnt = f" → {count} rows" if count is not None else ""
        self.logger.log(DB_READ_LEVEL,
                        f"DB SELECT ← {table} {filters}{cnt}")

    def db_error(self, operation: str, error: str):
        """Log database error."""
        self.logger.error(f"DB ERROR [{operation}]: {error}")

    def get_log_file_path(self) -> str:
        return str(self.log_file)


# Singleton toàn cục
w9logger = Week9Logger()
