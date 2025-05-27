from django.contrib.admin import apps


class CustomAdminConfig(apps.AdminConfig):
    default_site = "custom_admin.sites.CustomAdminSite"

    def ready(self):
        super().ready()
        from .sites import custom_admin_site
        from django_celery_beat.models import (
            IntervalSchedule, CrontabSchedule,
            ClockedSchedule, SolarSchedule,
            PeriodicTask
        )
        from django_celery_beat.admin import (
            IntervalScheduleAdmin, CrontabScheduleAdmin,
            ClockedScheduleAdmin, SolarScheduleAdmin,
            PeriodicTaskAdmin
        )

        custom_admin_site.register(IntervalSchedule, IntervalScheduleAdmin)
        custom_admin_site.register(CrontabSchedule, CrontabScheduleAdmin)
        custom_admin_site.register(ClockedSchedule, ClockedScheduleAdmin)
        custom_admin_site.register(SolarSchedule, SolarScheduleAdmin)
        custom_admin_site.register(PeriodicTask, PeriodicTaskAdmin)
