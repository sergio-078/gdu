from django.apps import AppConfig


class AppSearchConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'app_search'
    verbose_name = 'Поиск'

    def ready(self):
        from . import entities  # noqa: F401 — наполняет REGISTRY
