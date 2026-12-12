"""
Logger - Hệ thống ghi log chi tiết cho Tuần 8 Multi-Agent Discussion
  - In màu sắc ra console/terminal (ANSI escape codes)
  - Lưu đồng thời vào file logs/week8_multi_agent_discussion.log
  - Các cấp độ: DEBUG, INFO, SUCCESS, WARNING, ERROR, SECTION, AGENT
"""
import logging
import os
import sys
from datetime import datetime
from pathlib import Path


# ─────────────────────────────────────────────
#  ANSI Color Codes
# ─────────────────────────────────────────────
class Colors:
    RESET       = "\033[0m"
    BOLD        = "\033[1m"
    DIM         = "\033[2m"

    BLACK       = "\033[30m"
    RED         = "\033[31m"
    GREEN       = "\033[32m"
    YELLOW      = "\033[33m"
    BLUE        = "\033[34m"
    MAGENTA     = "\033[35m"
    CYAN        = "\033[36m"
    WHITE       = "\033[37m"

    BRIGHT_RED      = "\033[91m"
    BRIGHT_GREEN    = "\033[92m"
    BRIGHT_YELLOW   = "\033[93m"
    BRIGHT_BLUE     = "\033[94m"
    BRIGHT_MAGENTA  = "\033[95m"
    BRIGHT_CYAN     = "\033[96m"
    BRIGHT_WHITE    = "\033[97m"

    BG_RED      = "\033[41m"
    BG_GREEN    = "\033[42m"
    BG_YELLOW   = "\033[43m"
    BG_BLUE     = "\033[44m"
    BG_MAGENTA  = "\033[45m"
    BG_CYAN     = "\033[46m"


# ─────────────────────────────────────────────
#  Colored Formatter (dành cho Console)
# ─────────────────────────────────────────────
LEVEL_COLORS = {
    "DEBUG":    Colors.DIM + Colors.WHITE,
    "INFO":     Colors.BRIGHT_BLUE,
    "SUCCESS":  Colors.BRIGHT_GREEN,
    "WARNING":  Colors.BRIGHT_YELLOW,
    "ERROR":    Colors.BRIGHT_RED,
    "CRITICAL": Colors.BOLD + Colors.BG_RED + Colors.WHITE,
    "SECTION":  Colors.BOLD + Colors.BRIGHT_CYAN,
    "AGENT":    Colors.BOLD + Colors.BRIGHT_MAGENTA,
    "SANDBOX":  Colors.BOLD + Colors.BRIGHT_YELLOW,
    "DISCUSS":  Colors.BOLD + Colors.BRIGHT_BLUE,
    "REPORT":   Colors.BOLD + Colors.GREEN,
}

LEVEL_ICONS = {
    "DEBUG":    "🔧",
    "INFO":     "ℹ️ ",
    "SUCCESS":  "✅",
    "WARNING":  "⚠️ ",
    "ERROR":    "❌",
    "CRITICAL": "💥",
    "SECTION":  "═══",
    "AGENT":    "🤖",
    "SANDBOX":  "🧪",
    "DISCUSS":  "💬",
    "REPORT":   "📄",
}

# Thêm custom levels
SUCCESS_LEVEL  = 25
SECTION_LEVEL  = 35
AGENT_LEVEL    = 22
SANDBOX_LEVEL  = 23
DISCUSS_LEVEL  = 24
REPORT_LEVEL   = 26

logging.addLevelName(SUCCESS_LEVEL,  "SUCCESS")
logging.addLevelName(SECTION_LEVEL,  "SECTION")
logging.addLevelName(AGENT_LEVEL,    "AGENT")
logging.addLevelName(SANDBOX_LEVEL,  "SANDBOX")
logging.addLevelName(DISCUSS_LEVEL,  "DISCUSS")
logging.addLevelName(REPORT_LEVEL,   "REPORT")


class ColoredFormatter(logging.Formatter):
    """Formatter tô màu cho console output."""

    def format(self, record: logging.LogRecord) -> str:
        level = record.levelname
        color = LEVEL_COLORS.get(level, Colors.WHITE)
        icon  = LEVEL_ICONS.get(level, "  ")
        reset = Colors.RESET

        ts    = datetime.fromtimestamp(record.created).strftime("%H:%M:%S")
        ts_str = f"{Colors.DIM}{ts}{reset}"

        # Level badge
        badge = f"{color}{Colors.BOLD}[{level:<7}]{reset}"

        # Message
        msg = record.getMessage()

        return f"{ts_str} {badge} {icon} {color}{msg}{reset}"


class PlainFormatter(logging.Formatter):
    """Formatter không màu cho file log."""

    def format(self, record: logging.LogRecord) -> str:
        ts  = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S")
        lvl = record.levelname
        msg = record.getMessage()
        return f"[{ts}] [{lvl:<7}] {msg}"


# ─────────────────────────────────────────────
#  Week8Logger - Singleton Logger chính
# ─────────────────────────────────────────────
class Week8Logger:
    """
    Logger chuyên dụng cho Tuần 8.
    - Console: màu sắc ANSI
    - File: logs/week8_multi_agent_discussion.log
    """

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

        # Tạo thư mục logs
        log_dir = Path(__file__).parent.parent.parent / "logs"
        log_dir.mkdir(exist_ok=True)
        self.log_file = log_dir / "week8_multi_agent_discussion.log"

        # Tạo logger gốc
        self.logger = logging.getLogger("week8")
        self.logger.setLevel(logging.DEBUG)
        self.logger.handlers.clear()

        # ── Console Handler (có màu) ──
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.DEBUG)
        console_handler.setFormatter(ColoredFormatter())

        # Bật ANSI trên Windows
        if sys.platform == "win32":
            try:
                import ctypes
                kernel32 = ctypes.windll.kernel32
                kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
            except Exception:
                pass

        # ── File Handler (không màu) ──
        file_handler = logging.FileHandler(self.log_file, encoding="utf-8", mode="a")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(PlainFormatter())

        self.logger.addHandler(console_handler)
        self.logger.addHandler(file_handler)

    # ── Convenience methods ──
    def debug(self, msg: str):    self.logger.debug(msg)
    def info(self, msg: str):     self.logger.info(msg)
    def warning(self, msg: str):  self.logger.warning(msg)
    def error(self, msg: str):    self.logger.error(msg)
    def critical(self, msg: str): self.logger.critical(msg)

    def success(self, msg: str):
        self.logger.log(SUCCESS_LEVEL, msg)

    def section(self, title: str, width: int = 70):
        """In một section header nổi bật."""
        border = "═" * width
        self.logger.log(SECTION_LEVEL, border)
        self.logger.log(SECTION_LEVEL, f"  {title.center(width - 4)}")
        self.logger.log(SECTION_LEVEL, border)

    def agent(self, agent_name: str, msg: str):
        self.logger.log(AGENT_LEVEL, f"[{agent_name.upper()}] {msg}")

    def sandbox(self, msg: str):
        self.logger.log(SANDBOX_LEVEL, msg)

    def discuss(self, msg: str):
        self.logger.log(DISCUSS_LEVEL, msg)

    def report(self, msg: str):
        self.logger.log(REPORT_LEVEL, msg)

    def separator(self, char: str = "─", width: int = 70):
        """In đường phân cách nhẹ."""
        self.logger.log(SECTION_LEVEL, char * width)

    def get_log_file_path(self) -> str:
        return str(self.log_file)


# ─────────────────────────────────────────────
#  Singleton instance toàn cục
# ─────────────────────────────────────────────
logger = Week8Logger()
