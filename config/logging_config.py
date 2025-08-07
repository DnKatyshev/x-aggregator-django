import glob
import os
import re
from logging import Filter, LogRecord
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

from django.utils import timezone
from uvicorn.logging import DefaultFormatter

BASE_DIR = Path(__file__).resolve().parent.parent
ARCHIVE_DIR_NAME = "arhiv"


class TransactionTimingFilter(Filter):
    def filter(self, record: LogRecord) -> bool:
        now = timezone.now()
        record.timestamp = now.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        if hasattr(record, "start_time") and isinstance(record.start_time, timezone.datetime):
            delta = now - record.start_time
            record.duration = f"{delta.total_seconds():.3f}"
        else:
            record.duration = "n/a"
        if not hasattr(record, "merchant"):
            record.merchant = "-"
        return True


class ArchiveTimedRotatingFileHandler(TimedRotatingFileHandler):
    """Rotate logs daily and move previous files into 'arhiv' with dates in names."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.suffix = "%Y-%m-%d"
        self.extMatch = re.compile(r"^\d{4}-\d{2}-\d{2}$")

    def rotation_filename(self, default_name: str) -> str:
        date_str = default_name.split(".")[-1]
        dir_name = os.path.dirname(self.baseFilename)
        base_name = os.path.basename(self.baseFilename)
        name, ext = os.path.splitext(base_name)
        archive_dir = os.path.join(dir_name, ARCHIVE_DIR_NAME)
        return os.path.join(archive_dir, f"{name}_{date_str}{ext}")

    def rotate(self, source: str, dest: str) -> None:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        super().rotate(source, dest)

    def getFilesToDelete(self):
        dir_name = os.path.dirname(self.baseFilename)
        archive_dir = os.path.join(dir_name, ARCHIVE_DIR_NAME)
        if not os.path.exists(archive_dir):
            return []
        base_name = os.path.basename(self.baseFilename)
        name, ext = os.path.splitext(base_name)
        pattern = os.path.join(archive_dir, f"{name}_*{ext}")
        files = sorted(glob.glob(pattern))
        if len(files) <= self.backupCount:
            return []
        return files[: len(files) - self.backupCount]


LOG_DIR = os.path.join(BASE_DIR, "var", "logs")
os.makedirs(LOG_DIR, exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "transaction_timing": {
            "()": TransactionTimingFilter,
        },
    },
    "formatters": {
        "uvicorn": {
            "()": DefaultFormatter,
            "fmt": "%(levelprefix)s %(asctime)s [%(name)s:%(lineno)d] %(message)s",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
        # "uvicorn_txn": {
        #     "()": DefaultFormatter,
        #     "fmt": "%(levelprefix)s %(timestamp)s TXN [%(name)s] %(message)s (dur=%(duration)ss)",
        #     "datefmt": "%Y-%m-%d %H:%M:%S",
        # },
        "txn": {
            "format": ("{timestamp}  TXN {levelname}  {message}  merchant={merchant}  (duration={duration}s)"),
            "style": "{",
        },
    },
    "handlers": {
        "file": {
            "level": "INFO",
            "class": "config.logging_config.ArchiveTimedRotatingFileHandler",
            "filename": os.path.join(LOG_DIR, "debug.log"),
            "when": "midnight",
            # "backupCount": 5,
            "formatter": "uvicorn",
        },
        "console": {
            "level": "DEBUG",
            "class": "logging.StreamHandler",
            "formatter": "uvicorn",
        },
        "txn_file": {
            "level": "INFO",
            "class": "config.logging_config.ArchiveTimedRotatingFileHandler",
            "filename": os.path.join(LOG_DIR, "transactions.log"),
            "when": "midnight",
            # "backupCount": 10,
            "formatter": "txn",
            "filters": ["transaction_timing"],
        },
    },
    "loggers": {
        "django": {
            "handlers": ["file", "console"],
            "level": "INFO",
            "propagate": True,
        },
        "UsersApp": {
            "handlers": ["file", "console"],
            "level": "DEBUG",
            "propagate": False,
        },
        "MerchantApp": {
            "handlers": ["file", "console"],
            "level": "DEBUG",
            "propagate": False,
        },
        "TraderApp": {
            "handlers": ["file", "console"],
            "level": "DEBUG",
            "propagate": False,
        },
        "FinanceApp": {
            "handlers": ["file", "console"],
            "level": "DEBUG",
            "propagate": True,
        },
        "AppealsApp": {
            "handlers": ["file", "console"],
            "level": "DEBUG",
            "propagate": True,
        },
        "transactions": {
            "handlers": ["txn_file", "console"],
            "level": "INFO",
        },
    },
}
