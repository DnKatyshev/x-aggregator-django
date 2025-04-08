from __future__ import absolute_import, unicode_literals
import os
from celery import Celery

# Установите настройки Django для Celery
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('x-aggregator')

# Используем строку для загрузки настроек Django (вместо os.environ)
app.config_from_object('django.conf:settings', namespace='CELERY')

# Автоматически обнаруживаем задачи в приложениях Django
app.autodiscover_tasks()
