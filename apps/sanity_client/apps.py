from django.apps import AppConfig


class SanityClientConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.sanity_client"
    verbose_name = "Sanity CMS Client"
