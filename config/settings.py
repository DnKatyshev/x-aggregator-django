import os
from pathlib import Path

from dotenv import load_dotenv

from .logging_config import LOGGING

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / "important/.env")

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = os.getenv("SECRET_KEY", "django-insecure-default-key")
DEBUG = os.getenv("DEBUG", "False") == "True"
ENV_TYPE = os.getenv("ENV_TYPE", "Production")
TEST = os.environ.get("TEST", None)

ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    #     "unfold",
    #     "unfold.admin",
    #     "unfold.dashboard",
    #     "unfold.widgets",
    # "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django_vite",
    "rest_framework",
    "django_celery_beat",
    "drf_yasg",
    "django_extensions",
    "corsheaders",
    "custom_admin.apps.CustomAdminConfig",
    "config",
    "MainApp",
    "UsersApp",
    "MerchantApp",
    "FinanceApp",
    "TraderApp",
    "AppealsApp",
    "OwnerApp",
    "utils",
    "bot",
    "agents",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.middleware.common.CommonMiddleware",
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
            "USER": os.getenv("POSTGRES_USER"),
            "PASSWORD": os.getenv("POSTGRES_PASSWORD"),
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


CORS_ALLOW_ALL_ORIGINS = True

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


MEDIA_URL = "/media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = os.getenv("REDIS_PORT", "6379")
REDIS_CELERY_DB = 0
REDIS_CASCADE_DB = 1

if TEST:
    CELERY_BROKER_URL = "memory://"
    CELERY_RESULT_BACKEND = "cache+memory://"
    CELERY_ALWAYS_EAGER = True
    CELERY_TASK_ALWAYS_EAGER = True
    CELERY_TASK_EAGER_PROPAGATES = True
else:
    CELERY_BROKER_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_CELERY_DB}"
    CELERY_RESULT_BACKEND = f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_CELERY_DB}"

CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE

URL_SMI = os.getenv("URL_SMI", "http://localhost:9000/")

BOT_TOKEN = os.getenv("BOT_TOKEN", None)

XPAYMENTS_API_KEY = os.getenv("XPAYMENTS_API_KEY", None)

CRYPTOPOLY_API_KEY = os.getenv("CRYPTOPOLY_API_KEY", None)
CRYPTOPOLY_SECRET = os.getenv("CRYPTOPOLY_SECRET", None)

PAYUP_API_KEY = os.getenv("PAYUP_API_KEY", None)
PAYUP_API_SECRET = os.getenv("PAYUP_API_SECRET", None)

SWEETS_API_KEY = os.getenv("SWEETS_API_KEY", None)

GOLDENPAY_API_KEY = os.getenv("GOLDENPAY_API_KEY", None)

PANDAPAY_API_KEY = os.getenv("PANDAPAY_API_KEY", None)
PANDAPAY_SECRET = os.getenv("PANDAPAY_SECRET", None)

FIREEX_API_KEY = os.getenv("FIREEX_API_KEY", None)

BNPAY_API_KEY = os.getenv("BNPAY_API_KEY", None)
BNPAY_SECRET = os.getenv("BNPAY_SECRET", None)

WELLBIT_API_KEY = os.getenv("WELLBIT_API_KEY", None)
WELLBIT_SECRET = os.getenv("WELLBIT_SECRET", None)

HM_AUTH_TOKEN = os.getenv("HM_AUTH_TOKEN", None)
HM_SIGN_TOKEN = os.getenv("HM_SIGN_TOKEN", None)

PAYMATRIX_OTP_TOKEN = os.getenv("PAYMATRIX_OTP_TOKEN", None)
PAYMATRIX_SSO_LOGIN = os.getenv("PAYMATRIX_SSO_LOGIN", None)

AISPAY_API_KEY = os.getenv("AISPAY_API_KEY", None)
AISPAY_SECRET = os.getenv("AISPAY_SECRET", None)

STATIC_URL = "/static/"

# 1) Where collectstatic will dump everything for production
STATIC_ROOT = BASE_DIR / "staticfiles"

# 2) Where Django finds your “source” static assets in dev
STATICFILES_DIRS = [
    BASE_DIR / "static",
]

DJANGO_VITE = {
    "default": {
        "dev_mode": DEBUG,
        # in prod, after collectstatic, this file lives in STATIC_ROOT/flow/dist/manifest.json
        "manifest_path": (
            BASE_DIR / "static" / "flow" / "dist" / "manifest.json" if DEBUG else BASE_DIR / "staticfiles" / "flow" / "dist" / "manifest.json"
        ),
        "static_url_prefix": "flow/dist/",
    }
}
STATICFILES_STORAGE = "whitenoise.storage.CompressedManifestStaticFilesStorage"
