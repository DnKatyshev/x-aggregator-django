# config/asgi.py

import os
from asgiref.wsgi import WsgiToAsgi
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

# Это ваше WSGI-приложение, где уже настроен WhiteNoiseMiddleware
wsgi_app = get_wsgi_application()

# Обёртка, чтобы Uvicorn мог его запустить как ASGI
application = WsgiToAsgi(wsgi_app)
