import os
import time
from logging import Filter, LogRecord
from pathlib import Path

from django.utils import timezone
from dotenv import load_dotenv
from uvicorn.logging import DefaultFormatter

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / "important/.env")

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv("SECRET_KEY", "django-insecure-default-key")
DEBUG = os.getenv("DEBUG", "False") == "True"
ENV_TYPE = os.getenv("ENV_TYPE", "Production")

ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "custom_admin.apps.CustomAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "config",
    "MainApp",
    "UsersApp",
    "MerchantApp",
    "FinanceApp",
    "TraderApp",
    "AppealsApp",
    "OwnerApp",
    "utils",
    "drf_yasg",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = (
    {
        "default": {
            "ENGINE": "django.db.backends.postgresql_psycopg2",
            "NAME": os.getenv("POSTGRES_NAME", "xaggregator"),
            "USER": os.getenv("POSTGRES_USER", "monikazakaryan"),
            "PASSWORD": os.getenv("POSTGRES_PASSWORD", "Insomnia.901"),
            "HOST": os.getenv("POSTGRES_HOST", "localhost"),
            "PORT": os.getenv("POSTGRES_PORT", "5432"),
        }
    }
    if ENV_TYPE != "development"
    else {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
)

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
]

if ENV_TYPE == "development":
    SECURE_SSL_REDIRECT = False
    SESSION_COOKIE_SECURE = False
    CSRF_COOKIE_SECURE = False
    SECURE_PROXY_SSL_HEADER = None
else:
    CSRF_TRUSTED_ORIGINS = [
        "https://goatx.me",
    ]
    SECURE_SSL_REDIRECT = False
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    CSRF_COOKIE_SAMESITE = "Lax"
    USE_X_FORWARDED_HOST = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

AUTH_USER_MODEL = "UsersApp.UserAccounts"

LANGUAGE_CODE = "ru-ru"

TIME_ZONE = "Europe/Moscow"

USE_I18N = True

USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")
STATICFILES_DIRS = [
    os.path.join(BASE_DIR, "static"),
]
MEDIA_URL = "/media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


class TransactionTimingFilter(Filter):
    """
    Добавляет в record дополнительное поле duration (в секундах).
    Ожидается, что в момент логирования вы передаёте record.start_time.
    """

    def filter(self, record: LogRecord) -> bool:
        now = timezone.now()
        record.timestamp = now.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        if hasattr(record, "start_time") and isinstance(record.start_time, timezone.datetime):
            delta = now - record.start_time
            record.duration = f"{delta.total_seconds():.3f}"
        else:
            record.duration = "n/a"
        return True


LOG_DIR = os.path.join(BASE_DIR, "var", "logs")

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
            "format": ("{timestamp}  TXN {levelname}  {message}  (duration={duration}s)"),
            "style": "{",
        },
    },
    "handlers": {
        "file": {
            "level": "INFO",
            "class": "logging.handlers.RotatingFileHandler",
            "filename": os.path.join(LOG_DIR, "debug.log"),
            "maxBytes": 1024 * 1024 * 5,  # 5 MB
            "backupCount": 5,
            "formatter": "uvicorn",
        },
        "console": {
            "level": "DEBUG",
            "class": "logging.StreamHandler",
            "formatter": "uvicorn",
        },
        # отдельный лог для сделки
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
        "transactions": {
            "handlers": ["txn_file", "console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = os.getenv("REDIS_PORT", "6379")
REDIS_CELERY_DB = 0

CELERY_BROKER_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_CELERY_DB}"
CELERY_RESULT_BACKEND = f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_CELERY_DB}"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

URL_SMI = os.getenv("URL_SMI", "http://localhost:9000")
