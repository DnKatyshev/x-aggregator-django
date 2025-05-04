from django.apps import AppConfig


class AppealsappConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "AppealsApp"
    verbose_name = "💢 Аппеляции"

    def ready(self):
        import AppealsApp.receivers
