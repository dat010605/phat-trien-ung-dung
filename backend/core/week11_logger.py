# -*- coding: utf-8 -*-
"""
week11_logger.py — Logger chuyên dụng Tuần 11: End-to-End Test & Benchmark Suite
================================================================================
Ghi nhận toàn bộ kịch bản kiểm thử E2E:
  - Giả lập Webhook PR payload
  - Tiến trình phân tích 3 Agent (Reviewer, Security, QA Sandbox)
  - Vòng tranh luận chéo 5 vòng & Consensus Report
  - Đẩy Git Comment (Dry-run/Live), Lưu Database & Đồng bộ Analytics FAQ
  - Bảng tổng kết đối chiếu Ground Truth và tính Precision, Recall, F1-Score

Log file: logs/week11_e2e_test_report.log
Terminal: ANSI color output formatted for screenshot reporting.
"""
import logging
import sys
import os
from datetime import datetime
from typing import Optional

# ── ANSI Color Codes ──────────────────────────────────────────────────────────
class C:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    ITALIC  = "\033[3m"
    UNDER   = "\033[4m"

    RED     = "\033[31m"
    GREEN   = "\033[32m"
    YELLOW  = "\033[33m"
    BLUE    = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN    = "\033[36m"
    WHITE   = "\033[37m"

    BG_DARK = "\033[40m"
    BG_BLUE = "\033[44m"
    BG_GREEN= "\033[42m"
    BG_RED  = "\033[41m"

    # Bright variants
    B_RED     = "\033[91m"
    B_GREEN   = "\033[92m"
    B_YELLOW  = "\033[93m"
    B_BLUE    = "\033[94m"
    B_MAGENTA = "\033[95m"
    B_CYAN    = "\033[96m"
    B_WHITE   = "\033[97m"


# ── Custom Log Levels ─────────────────────────────────────────────────────────
LEVEL_E2E_STEP   = 26  # Từng bước kịch bản E2E (1-5)
LEVEL_AGENT_ACT  = 27  # Hành động của Agent (Reviewer, Security, QA)
LEVEL_CONSENSUS  = 28  # Thống nhất sau tranh luận
LEVEL_METRIC     = 29  # Chỉ số Precision / Recall / F1
LEVEL_SECTION11  = 35  # Phân đoạn báo cáo
LEVEL_SUCCESS11  = 36  # Thành công toàn diện

logging.addLevelName(LEVEL_E2E_STEP,  "E2E_STEP ")
logging.addLevelName(LEVEL_AGENT_ACT, "AGENT_ACT")
logging.addLevelName(LEVEL_CONSENSUS, "CONSENSUS")
logging.addLevelName(LEVEL_METRIC,    "METRICS  ")
logging.addLevelName(LEVEL_SECTION11, "SECTION  ")
logging.addLevelName(LEVEL_SUCCESS11, "SUCCESS11")


class SafeStreamHandler(logging.StreamHandler):
    """Handler an toàn chống lỗi UnicodeEncodeError trên console Windows cp1252."""
    def emit(self, record):
        try:
            msg = self.format(record)
            stream = self.stream
            try:
                stream.write(msg + self.terminator)
            except UnicodeEncodeError:
                safe_msg = msg.encode("ascii", errors="replace").decode("ascii")
                stream.write(safe_msg + self.terminator)
            self.flush()
        except Exception:
            self.handleError(record)


class Week11Formatter(logging.Formatter):
    """Formatter tùy chỉnh cho file log và terminal."""

    TAG_COLORS = {
        "E2E_STEP ": C.B_CYAN,
        "AGENT_ACT": C.B_MAGENTA,
        "CONSENSUS": C.B_BLUE,
        "METRICS  ": C.B_YELLOW,
        "SECTION  ": C.B_WHITE + C.BOLD,
        "SUCCESS11": C.B_GREEN + C.BOLD,
        "INFO     ": C.WHITE,
        "WARNING  ": C.B_YELLOW,
        "ERROR    ": C.B_RED + C.BOLD,
        "DEBUG    ": C.DIM,
    }

    def __init__(self, use_color: bool = False):
        super().__init__()
        self.use_color = use_color

    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        lvl = record.levelname.ljust(9)
        msg = record.getMessage()

        if not self.use_color:
            return f"[{ts}] [{lvl}] {msg}"

        color = self.TAG_COLORS.get(lvl.strip(), C.WHITE)
        return f"{C.DIM}[{ts}]{C.RESET} {color}[{lvl}]{C.RESET} {msg}"


class Week11Logger:
    """Singleton quản lý log tuần 11."""

    def __init__(self, log_path: Optional[str] = None):
        if log_path is None:
            root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            log_path = os.path.join(root_dir, "logs", "week11_e2e_test_report.log")

        self.log_path = log_path
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)

        self._logger = logging.getLogger("devsecops.week11")
        self._logger.setLevel(logging.DEBUG)
        self._logger.handlers.clear()

        # 1. File Handler (UTF-8, No Color)
        file_handler = logging.FileHandler(self.log_path, mode="a", encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(Week11Formatter(use_color=False))
        self._logger.addHandler(file_handler)

        # 2. Console Handler (Safe, Color)
        console_handler = SafeStreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(Week11Formatter(use_color=True))
        self._logger.addHandler(console_handler)

    def log(self, level: int, msg: str):
        self._logger.log(level, msg)

    def info(self, msg: str):
        self._logger.info(msg)

    def warning(self, msg: str):
        self._logger.warning(msg)

    def error(self, msg: str):
        self._logger.error(msg)

    def debug(self, msg: str):
        self._logger.debug(msg)

    def e2e_step(self, step_num: int, total_steps: int, title: str):
        msg = f"{C.B_CYAN}{C.BOLD}[BƯỚC {step_num}/{total_steps}]{C.RESET} {C.B_WHITE}{title}{C.RESET}"
        self.log(LEVEL_E2E_STEP, f"[BƯỚC {step_num}/{total_steps}] {title}")

    def agent_act(self, agent_name: str, action: str, details: str = ""):
        extra = f" | {details}" if details else ""
        self.log(LEVEL_AGENT_ACT, f"Agent [{agent_name}] -> {action}{extra}")

    def consensus(self, msg: str):
        self.log(LEVEL_CONSENSUS, f"Consensus -> {msg}")

    def metrics(self, metric_name: str, value_str: str, target_str: str = ""):
        target = f" (Mục tiêu: {target_str})" if target_str else ""
        self.log(LEVEL_METRIC, f"{metric_name.upper()}: {value_str}{target}")

    def section(self, title: str):
        bar = "═" * 76
        self.log(LEVEL_SECTION11, bar)
        self.log(LEVEL_SECTION11, f"   {title.upper()}   ")
        self.log(LEVEL_SECTION11, bar)

    def divider(self):
        line = "─" * 76
        self.log(LEVEL_SECTION11, line)

    def success(self, msg: str):
        self.log(LEVEL_SUCCESS11, f"🎯 {msg}")


# Instance dùng chung toàn hệ thống
w11logger = Week11Logger()

