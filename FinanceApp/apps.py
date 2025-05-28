from django.apps import AppConfig

import config.celery


class FinanceappConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "FinanceApp"
    verbose_name = "💰 Ордера и финансы"

    def ready(self):
        import FinanceApp.signals
        import FinanceApp.tasks
