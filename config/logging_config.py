import os
from logging import Filter, LogRecord
from pathlib import Path

from django.utils import timezone
from uvicorn.logging import DefaultFormatter

BASE_DIR = Path(__file__).resolve().parent.parent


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
            "class": "logging.handlers.RotatingFileHandler",
            "filename": os.path.join(LOG_DIR, "debug.log"),
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 5,
            "formatter": "uvicorn",
        },
        "console": {
            "level": "DEBUG",
            "class": "logging.StreamHandler",
            "formatter": "uvicorn",
        },
        "txn_file": {
            "level": "INFO",
            "class": "logging.handlers.RotatingFileHandler",
            "filename": os.path.join(LOG_DIR, "transactions.log"),
            "maxBytes": 10 * 1024 * 1024,
            "backupCount": 10,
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
