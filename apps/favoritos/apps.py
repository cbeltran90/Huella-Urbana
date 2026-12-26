from django.apps import AppConfig


class FavoritosConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.favoritos"

    def ready(self):
        from . import eliminacion  # noqa: F401 (registra su paso al eliminar una cuenta)
