"""
Week 10 Logger — Ghi log chuyên dụng cho Webhook Async Queue, Performance Metrics & Dashboard Analytics
──────────────────────────────────────────────────────────────────────────────────────────────────────────
Output:
  - Terminal: Màu ANSI sống động, timestamps chi tiết tới mili-giây
  - File:     logs/week10_dashboard_async.log

Ghi lại:
  - Hàng đợi Async: Enqueue, Dequeue, Worker start, Worker finish, Queue Wait Time, Exec Time
  - Webhook response latency (< 20ms non-blocking)
  - Thuật toán phân tích thống kê lỗi & FAQ mining
  - API endpoints analytics & queue monitoring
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
    ITALIC  = "\033[3m"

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
    BG_PURPLE = "\033[45m"


# ─────────────────────────────────────────────
#  Custom Levels cho Tuần 10
# ─────────────────────────────────────────────
QUEUE_ENQUEUE_LEVEL   = 26
QUEUE_EXEC_LEVEL      = 27
QUEUE_STATS_LEVEL     = 28
ANALYTICS_QUERY_LEVEL = 29
SECTION10_LEVEL       = 35
SUCCESS10_LEVEL       = 30

logging.addLevelName(QUEUE_ENQUEUE_LEVEL,   "ASYNC_IN")
logging.addLevelName(QUEUE_EXEC_LEVEL,      "ASYNC_RUN")
logging.addLevelName(QUEUE_STATS_LEVEL,     "QUEUE_STAT")
logging.addLevelName(ANALYTICS_QUERY_LEVEL, "STATS_FAQ")
logging.addLevelName(SECTION10_LEVEL,       "SECTION10")
logging.addLevelName(SUCCESS10_LEVEL,       "SUCCESS10")

LEVEL_COLORS = {
    "DEBUG":      C.DIM + C.WHITE,
    "INFO":       C.BRIGHT_BLUE,
    "SUCCESS10":  C.BOLD + C.BRIGHT_GREEN,
    "WARNING":    C.BRIGHT_YELLOW,
    "ERROR":      C.BOLD + C.BRIGHT_RED,
    "CRITICAL":   C.BOLD + C.BG_RED + C.WHITE,
    "SECTION10":  C.BOLD + C.BRIGHT_CYAN,
    "ASYNC_IN":   C.BOLD + C.BRIGHT_MAGENTA,
    "ASYNC_RUN":  C.BOLD + C.BRIGHT_YELLOW,
    "QUEUE_STAT": C.BRIGHT_CYAN,
    "STATS_FAQ":  C.BOLD + C.BRIGHT_GREEN,
}

LEVEL_ICONS = {
    "DEBUG":      "🔧",
    "INFO":       "ℹ️ ",
    "SUCCESS10":  "✅",
    "WARNING":    "⚠️ ",
    "ERROR":      "❌",
    "CRITICAL":   "💥",
    "SECTION10":  "══",
    "ASYNC_IN":   "📥",
    "ASYNC_RUN":  "⚡",
    "QUEUE_STAT": "⏱️ ",
    "STATS_FAQ":  "📊",
}


class Week10ColoredFormatter(logging.Formatter):
    def format(self, record):
        level  = record.levelname
        color  = LEVEL_COLORS.get(level, C.WHITE)
        icon   = LEVEL_ICONS.get(level, "  ")
        ts     = datetime.fromtimestamp(record.created).strftime("%H:%M:%S.%f")[:-3]
        ts_str = f"{C.DIM}{ts}{C.RESET}"
        badge  = f"{color}{C.BOLD}[{level:<10}]{C.RESET}"
        msg    = record.getMessage()
        return f"{ts_str} {badge} {icon} {color}{msg}{C.RESET}"


class Week10PlainFormatter(logging.Formatter):
    def format(self, record):
        ts  = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        lvl = record.levelname
        msg = record.getMessage()
        return f"[{ts}] [{lvl:<10}] {msg}"


class Week10Logger:
    """Logger chuyên dụng Tuần 10 — Hàng đợi Async + Dashboard Analytics."""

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
        self.log_file = log_dir / "week10_dashboard_async.log"

        self.logger = logging.getLogger("week10")
        self.logger.setLevel(logging.DEBUG)
        self.logger.handlers.clear()

        # Bật UTF-8 và màu ANSI trên console Windows
        if sys.platform == "win32":
            try:
                if hasattr(sys.stdout, "reconfigure"):
                    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
                if hasattr(sys.stderr, "reconfigure"):
                    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
                import ctypes
                ctypes.windll.kernel32.SetConsoleMode(
                    ctypes.windll.kernel32.GetStdHandle(-11), 7
                )
            except Exception:
                pass

        class SafeStreamHandler(logging.StreamHandler):
            def emit(self, record):
                try:
                    msg = self.format(record)
                    stream = self.stream
                    try:
                        stream.write(msg + self.terminator)
                    except UnicodeEncodeError:
                        stream.write(msg.encode("ascii", "replace").decode("ascii") + self.terminator)
                    self.flush()
                except Exception:
                    self.handleError(record)

        ch = SafeStreamHandler(sys.stdout)
        ch.setLevel(logging.DEBUG)
        ch.setFormatter(Week10ColoredFormatter())

        fh = logging.FileHandler(self.log_file, encoding="utf-8", mode="a")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(Week10PlainFormatter())

        self.logger.addHandler(ch)
        self.logger.addHandler(fh)
        self.logger.propagate = False

    # ── Base methods ──
    def debug(self, msg):    self.logger.debug(msg)
    def info(self, msg):     self.logger.info(msg)
    def warning(self, msg):  self.logger.warning(msg)
    def error(self, msg):    self.logger.error(msg)
    def critical(self, msg): self.logger.critical(msg)

    def success(self, msg):
        self.logger.log(SUCCESS10_LEVEL, msg)

    def section(self, title: str, width: int = 74):
        border = "═" * width
        self.logger.log(SECTION10_LEVEL, border)
        self.logger.log(SECTION10_LEVEL, f"  {title.center(width - 4)}")
        self.logger.log(SECTION10_LEVEL, border)

    def separator(self, char="─", width: int = 74):
        self.logger.log(SECTION10_LEVEL, char * width)

    # ── Async Queue specific logging ──
    def queue_enqueue(self, task_id: str, pr_number: int, repo_name: str, queue_size: int, response_ms: float):
        """Log khi một PR được đẩy vào hàng đợi bất đồng bộ."""
        self.logger.log(
            QUEUE_ENQUEUE_LEVEL,
            f"PR #{pr_number} [{repo_name}] → ENQUEUED (task={task_id}) | "
            f"Queue size: {queue_size} | Webhook ACK: {response_ms:.2f}ms"
        )

    def queue_exec_start(self, worker_id: str, task_id: str, pr_number: int, wait_time_ms: float):
        """Log khi Worker lấy task từ queue bắt đầu xử lý."""
        self.logger.log(
            QUEUE_EXEC_LEVEL,
            f"Worker [{worker_id}] STARTING task {task_id} (PR #{pr_number}) | "
            f"Wait in queue: {wait_time_ms:.1f}ms"
        )

    def queue_exec_complete(self, worker_id: str, task_id: str, pr_number: int, exec_time_ms: float, total_time_ms: float, status: str = "SUCCESS"):
        """Log khi Worker hoàn tất review PR."""
        icon = "✅" if status == "SUCCESS" else "❌"
        self.logger.log(
            QUEUE_EXEC_LEVEL,
            f"Worker [{worker_id}] COMPLETED {task_id} (PR #{pr_number}) {icon} | "
            f"Exec time: {exec_time_ms:.1f}ms | Total latency: {total_time_ms:.1f}ms"
        )

    def queue_metrics(self, active_workers: int, pending_tasks: int, total_processed: int, avg_wait_ms: float, avg_exec_ms: float):
        """Ghi log thống kê hiệu năng hàng đợi."""
        self.logger.log(
            QUEUE_STATS_LEVEL,
            f"QUEUE METRICS → Active Workers: {active_workers} | Pending: {pending_tasks} | "
            f"Processed: {total_processed} | Avg Wait: {avg_wait_ms:.1f}ms | Avg Exec: {avg_exec_ms:.1f}ms"
        )

    # ── Analytics specific logging ──
    def analytics_query(self, query_name: str, total_records: int, elapsed_ms: float, details: str = ""):
        """Ghi log khi thực hiện phân tích thống kê lỗi hoặc tổng hợp FAQ."""
        detail_str = f" | {details}" if details else ""
        self.logger.log(
            ANALYTICS_QUERY_LEVEL,
            f"ANALYTICS [{query_name}] → Processed {total_records} records in {elapsed_ms:.2f}ms{detail_str}"
        )

    def get_log_file_path(self) -> str:
        return str(self.log_file)


# Singleton instance
w10logger = Week10Logger()
