"""
ASGI config for config project.

It exposes the ASGI callable as a module-level variable named ``application``.

Для WhiteNoise: статические файлы будут отдаваться по URL /static/ из папки STATIC_ROOT.
"""

import os
from pathlib import Path

from django.core.asgi import get_asgi_application
from whitenoise import WhiteNoise
from asgiref.wsgi import WsgiToAsgi

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Поднимаем «сырое» Django-ASGI приложение
django_asgi_app = get_asgi_application()

# Определяем путь до папки со статикой (STATIC_ROOT)
BASE_DIR = Path(__file__).resolve().parent.parent
static_root = BASE_DIR / "staticfiles"

# Оборачиваем приложение в WhiteNoise (WSGI) и превращаем в ASGI
application = WsgiToAsgi(
    WhiteNoise(
        django_asgi_app,
        root=str(static_root),  # папка, куда collectstatic складывает файлы
        prefix="static/",       # STATIC_URL = '/static/'
    )
)
