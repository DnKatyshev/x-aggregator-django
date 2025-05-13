from django.contrib.admin import apps


class CustomAdminConfig(apps.AdminConfig):
    default_site = "custom_admin.sites.AdminSite"
