"""
Logging configuration for the code review backend.

Call setup_logging() once at startup (in main.py).
After that, every module's getLogger(__name__) works automatically.

Output:
  - Console  : coloured, human-readable (INFO and above)
  - File     : logs/app.log, JSON-ish lines, rotates at 10 MB, keeps 5 backups
"""

from __future__ import annotations

import logging
import logging.handlers
import sys
from pathlib import Path

LOG_DIR = Path("logs")
LOG_FILE = LOG_DIR / "app.log"

# Format strings
_CONSOLE_FMT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_FILE_FMT    = "%(asctime)s | %(levelname)-8s | %(name)s | %(funcName)s:%(lineno)d | %(message)s"
_DATE_FMT    = "%Y-%m-%d %H:%M:%S"


class _ColourFormatter(logging.Formatter):
    """Add ANSI colour codes to levelname for console output."""

    _COLOURS = {
        logging.DEBUG:    "\033[37m",    # white
        logging.INFO:     "\033[36m",    # cyan
        logging.WARNING:  "\033[33m",    # yellow
        logging.ERROR:    "\033[31m",    # red
        logging.CRITICAL: "\033[1;31m",  # bold red
    }
    _RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        colour = self._COLOURS.get(record.levelno, "")
        record.levelname = f"{colour}{record.levelname}{self._RESET}"
        return super().format(record)


def setup_logging(level: str = "INFO") -> None:
    """
    Configure the root logger with console + rotating-file handlers.

    Parameters
    ----------
    level:
        Minimum log level as a string, e.g. "DEBUG", "INFO", "WARNING".
        Defaults to "INFO"; override via the LOG_LEVEL env var in main.py.
    """
    LOG_DIR.mkdir(exist_ok=True)

    numeric_level = getattr(logging, level.upper(), logging.INFO)

    # ── Console handler ───────────────────────────────────────────────────────
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(numeric_level)
    console.setFormatter(
        _ColourFormatter(fmt=_CONSOLE_FMT, datefmt=_DATE_FMT)
    )

    # ── Rotating file handler ─────────────────────────────────────────────────
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_FILE,
        maxBytes=10 * 1024 * 1024,   # 10 MB per file
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)   # file always captures DEBUG+
    file_handler.setFormatter(
        logging.Formatter(fmt=_FILE_FMT, datefmt=_DATE_FMT)
    )

    # ── Root logger ───────────────────────────────────────────────────────────
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)           # let handlers decide their own floors
    root.handlers.clear()                  # remove any default handlers
    root.addHandler(console)
    root.addHandler(file_handler)

    # ── Quieten noisy third-party loggers ─────────────────────────────────────
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("anthropic").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    logging.getLogger(__name__).info(
        "Logging initialised — level=%s  file=%s", level.upper(), LOG_FILE
    )