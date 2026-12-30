from django.apps import AppConfig


class UnicornConfig(AppConfig):
    name = "django_unicorn"
    verbose_name = "Unicorn"

    def ready(self):
        # Registers the system checks
        from django_unicorn import checks  # noqa: F401, PLC0415
